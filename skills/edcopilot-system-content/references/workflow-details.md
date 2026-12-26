# Workflow details

Markers, log checks, branches and the git rules that hold a cycle together.
Related references: [`new-system-interview.md`](new-system-interview.md),
[`update-interview.md`](update-interview.md),
[`writing-brief.md`](writing-brief.md), [`rules.md`](rules.md).

## Two roots

Two root directories, never confused:

- **The content root** holds the dossiers, rules, config, the generated family
  files and its git history. `edcg.py save-definition` and `edcg.py init` write
  here.
- **The EDCoPilot root** is the directory the game installs into (e.g.
  `C:\EDCoPilot`). The skill derives the custom-files folder as
  `<root>\User custom files` and refuses when that child is missing. The
  custom-files folder holds `EDCoPilot.SpeechExtensions.Custom.txt`;
  `edcg.py push` and the marker commands write there, and nothing else does.

The skill writes only the live custom file and marker lines in the runtime
folder. It never edits game configuration, keybinds or other EDCoPilot files.

## Environment variables

Every `EDCG_*` setting is read from the environment; none is required. A variable
that is unset or empty falls back to the default in the table.

| Variable | Effect |
|---|---|
| `EDCG_EDCOPILOT_ROOT` | EDCoPilot's root — the directory the game installs into (e.g. `C:\EDCoPilot`). The custom-files folder is derived as `<root>\User custom files`; a value that names the custom-files folder itself is diagnosed, not reinterpreted. Resolution order: this variable when it names a usable root, then `roots.edcopilot` in the content repository's config file (a relative value resolves against the content root), then ask the user. |
| `EDCG_CONTENT_DEFINITIONS_ROOT` | Content root override. Defaults to the current working directory; it must name an existing writable directory. |
| `EDCG_EDCOPILOT_LOGS_DIR` | GUI-log directory override. Defaults to `logs/` inside the EDCoPilot root when present there, falling back to the `logs/` sibling of the root. This overrides only the GUI-log directory; the real app log is always read from `<EDCoPilot root>/Session summaries/CoPilotLog.<timestamp>.txt`. |
| `EDCG_JOURNAL_DIR` | Elite Dangerous journal directory override. When set, this path is checked first for Journal.*.log files. If found, it's used; otherwise falls through to the platform-specific candidates. |
| `EDCG_AUTO_COMMIT` | Gates the tool's commits: `push`, `write-content`, `markdb add` and `markdb remove` commit when it is true (the default). `save-definition` always commits, and `init` commits unless `--no-git` was passed. |
| `EDCG_INARA_API_KEY` | Inara API key. When unset, Inara checks are skipped and `audit` reports "Inara API key is not configured." — the answer to "why is Inara unavailable". |
| `EDCG_SPANSH_ENABLED` | Whether Spansh is queried. Defaults to true. |
| `EDCG_RAVEN_API_URL` | Raven Colonial base URL. Defaults to the hosted Raven Colonial service. |

`EDCG_LOG_LEVEL` and `EDCG_DEEPL_API_KEY` are ignored by this version: nothing
reads them, so setting either changes nothing.

## The marker cycle

Content is invisible to EDCoPilot's database until a tag carries an `UPDATEDB`
line. The marker goes on the line **after** its tag line.

1. Write and validate the content; close EDCoPilot first.
2. Run `edcg.py write-content`. It appends each block below its two-line
   attribution pair to the generated family file and makes one commit in the
   content repository.
3. Run `edcg.py push --system <name>`. It deploys that system's blocks from
   the generated family file into the live custom file — surgical, system-scoped,
   backing the live file up first — and commits the runtime repository when it
   is a git repo and auto-commit is on.
4. Run `edcg.py markdb add` with every tag in the block (repeat `--tag` or send
   a JSON payload with `tags`). Every marker lands in one write and one commit.
   The command prints a warning for any requested tag that matched no authored
   content: compare `modified_tags` to the tags you passed, and stop and
   reconcile the station or tag name before proceeding.
5. Ask the user to restart EDCoPilot, then confirm they did.
6. Run `edcg.py check-logs` and show the report.
7. Ask the user to test the content in game and upload the database from inside
   EDCoPilot, then run `edcg.py markdb remove` with the same tags. Every marker
   clears in one write and one commit. A missing tag in `modified_tags` matched
   no authored content: stop and reconcile the station or tag name before
   proceeding.

Do not add `UPDATEDB` by hand before `edcg.py markdb add`: the script owns the
marker and the commit. If a tag disappears from the file, stop and find out why
before adding it back. Each marker is preserved by a rewrite, so editing lines
never silently drops the update.

**Push selection and the attribution pair.** `edcg.py push --system <name>`
selects blocks by tag-name containment: a block is a target when its tag line
contains the system name as a case-insensitive substring. Current blocks carry
the two-line pair, which has no `system=` field, so every one of them selects
this way (the live file already works this way). Legacy `<!-- provenance: … -->`
markers that still carry `system=<slug>` continue to select by that exact slug
match. Containment is deliberately broad: a short system name can over-match a
block that belongs to another system, so review what a push selected before
restarting EDCoPilot.

### markdb failure modes

- **Missing custom file** — `edcg.py markdb add` and `edcg.py markdb remove`
  exit 1 with `custom file not found: <expected path> (EDCoPilot root: <root>)`.
  Nothing was marked. Write and validate the content first (`write-content`),
  push it (`push`), then repeat the marker cycle.
- **Unresolved EDCoPilot root** - the command exits 1 with the resolver's
  message. Set `EDCG_EDCOPILOT_ROOT` or store `roots.edcopilot` in the content
  repository's config file. The config file carries a machine-specific absolute
  path: keep it out of version control (gitignore it in the content repository),
  so a clone on another machine resolves its own root rather than inheriting a
  stale one.
- **Tag matched no authored content** — the command still exits 0 but prints a
  warning naming the tags: compare `modified_tags` to the tags you passed, and
  reconcile the station or tag name before proceeding.

A tag rewritten by `edcg.py rewrite-tag` stays uncommitted until the next
`edcg.py write-content`, which owns the content commit in the content
repository. That is deliberate: one predictable content commit covers an append
and any staged rewrites.

## What check-logs reports

`edcg.py check-logs` reads two log sources: the GUI log at
`<EDCoPilot root>/logs/EDCoPilotGUI.log.<timestamp>.txt` (or
`EDCG_EDCOPILOT_LOGS_DIR` when the GUI logs live elsewhere), and the real app
log at `<EDCoPilot root>/Session summaries/CoPilotLog.<timestamp>.txt`. It
selects the newest relevant log after `--since` (default: the custom file's
modification time) across both sources. A log qualifies when its restart or
its update evidence is after `since`. CoPilotLog content timestamps are UTC
and are converted to local time, while their filenames and modification times
are local. A live custom file whose modification time was touched by EDCoPilot
at startup does not hide a post-`since` update line, and a stale GUI log never
hides a newer CoPilotLog (nor the reverse). Success lines — `updating global
database for SpeechExtension tag <tag>.` — are processed-update evidence, never
failures. It reports:

- `checked`, `log_path` and `since` — `--since` takes an ISO 8601 timestamp and
  defaults to the custom file's modification time;
- `failures` — one entry per failing tag with its reason and the raw log line;
- `skipped_update` — true when EDCoPilot did not process a change because the
  custom file was unchanged since the last update;
- `ok` — clean only when there are no failures and no skipped update;
- `summary` — a one-line explanation, and with `--system`, the failures are
  scoped to that system's tags.

Show the result per-tag. When a tag failed, the **user decides**: fix the
content and repeat the marker cycle, or accept the failure and continue. Do not
hide a failure, and do not remove markers to make a report look clean.

An `ok: false` with `checked: false` means no cycle can be checked yet: no log
was found after the marker add, or no custom file exists to date the cycle. The
summary names which, so say which one it is rather than calling it a pass. Both
of those cases exit 0 — nothing failed, there was simply nothing to check — while
an unresolvable EDCoPilot root exits 1, because no report can be produced at all.

## Advisory gates

None of these gates refuses; the agent asks and then obeys the answer.

- **Preview** — after the definition is saved, ask whether the user wants a
  small representative sample before the full generation. Show the
  `@SystemGreeting` block, one `@SystemBroadcast` line and one representative
  station's greeting, chatter and fact: **8-10 lines** at most. Take one round
  of changes, then continue.
- **Review choice** — ask whether to mark the content immediately or pause for a
  static or live review first. Static means the user reads the file or the diff;
  live means they restart EDCoPilot and listen. Live review is reliable for new
  tags; an updated existing tag may not refresh until `UPDATEDB` is added, so
  offer static review as the reliable path.
- **Restart** — after markers are added, ask the user to restart EDCoPilot and
  confirm before the log check.
- **Log check** — present the per-tag report before removing markers.
- **In-game test and upload** — after the log check, ask the user to test the
  content in game and upload the database from inside EDCoPilot. Only after they
  confirm, remove the markers.

Show a **progress table** at every gate, derived from the repository rather than
stored: `edcg.py branch status` for the active branch,
`edcg.py get-content --system <name>` for authored tags and their counts, the
live custom file for open `UPDATEDB` markers, and `context/systems/` for the
dossier and rules files. Read them together; the content repository is the state.

## Audit

`edcg.py audit --system <name>` answers "do the sources disagree?", not "what
has been written?" — derive that from the repository as the progress table
does. Audit compares Raven, the journal, Inara and Spansh without writing
anything. It reports the sources reached with record counts,
discrepancies by category and severity, totals, `passed` (false only for an
error-severity landability conflict between Raven and Spansh), the Raven
revision and the last journal visit.

An empty report with no evidence is not a pass. If a source was unavailable,
say so and let the user decide whether the remaining evidence is enough. A
missing journal station is expected until the player docks there.

## Branches

Branch state is read back from git, not remembered in a process. That is what
makes a cycle survive across separate command invocations.

```
edcg.py branch start <description>
edcg.py branch status
edcg.py branch review
edcg.py branch finalize          # --merge (default), --push
edcg.py branch abort            # --confirm to actually discard
```

`edcg.py branch start` creates and checks out a matching branch in both
repositories; it keeps no system list — read `context/systems/` and the branch
diff for that. When the runtime root is not a git repository, it makes a
timestamped **backup** of the custom file instead.
`edcg.py branch status` reports the active branch, each repository's current
branch and its uncommitted changes. `edcg.py branch review` prints the diff.
`edcg.py branch finalize` merges into the default branch and reports the merge
commits; `edcg.py branch abort --confirm` discards the branch and its commits.

`edcg.py branch finalize --push` reports what the push did in `push_status`:
`pushed` (every repository pushed), `partial` (some pushed, some refused),
`failed` (every push was refused), `nothing_to_push` (`--push` was asked for but
no repository had a branch to push) and `not_pushed` (`--push` was not
requested). It exits 1 for `failed`, `partial` and `nothing_to_push`, and 0 for
`pushed` and `not_pushed`: a refused or unattempted push is never a success, and
a push that succeeded is success even when no merge happened.

`--no-merge` cannot be combined with `--push`. A push carries the default branch
that the merge produces, so before a merge there is nothing to push; the pair is
rejected as a usage error (exit 2) naming both flags rather than dropping the
request silently.

Offer a branch before the work starts, never after artifacts exist. Never create
a branch the user did not ask for.

## Git rules

- A design or update cycle leaves exactly **three commits** in the runtime
  repository: deploy, marker add, marker remove. The content repository gets one
  commit per saved definition and one for the authored content.
- Subjects: `edcg: scaffold <system> — <summary>` and
  `edcg: update <system> — <summary>` for definitions, `edcg: content <system>`
  for authored content (both content repo), `edcg: deploy <system>` for the push
  into the live custom file, and `edcg: markdb add <n> tag(s)` and
  `edcg: markdb remove <n> tag(s)` for markers — the tag list goes in the commit body,
  and the marker commits land in the runtime repo.
- Every commit names its producer through a `Co-authored-by:` trailer. Pass the
  harness and model(s) actually in use as `commit_co_author`; the script adds
  the trailer. If you create a commit yourself, append the same trailer.
- `EDCG_AUTO_COMMIT` gates the tool's commits: `push`, `markdb add` and
  `markdb remove` commit in the runtime repository only when it is true, and
  `write-content` commits the authored content in the content repository only
  when it is true. `save-definition` always commits the content repository, and
  `init` commits the initial scaffold unless `--no-git` was passed. Turn the
  setting off only when the user explicitly wants to inspect changes before
  committing.
- A **dirty** tree is a stop condition: each script stages all changes in its
  repository, so unrelated edits would be swept into the tool's commit. Ask the
  user to commit or stash first.
- A two-line attribution pair (`<!-- Prompted-By: …` / `<!-- Authored-By: …`)
  marks the start of authored content, one marker per tag block. Validation
  reads from the last attribution marker, and `rewrite-tag` collapses
  intermediate markers before validating so an edit is still checked against
  every authored block. `rewrite-tag` does not commit; the next `write-content`
  owns the content commit. Legacy single-line `<!-- provenance: … -->` markers
  remain consumable (backward compatibility): the legacy comment keeps the
  historical package identifier deliberately, because that identifier is what
  keeps their markers parsing, and it is not the skill version. On legacy
  markers the version field carries the skill release version from
  `1.0.0-alpha.3` onward; markers from earlier builds carry `0.1.0` and remain
  valid, because `PROVENANCE_RE` matches the comment format, not the version
  (2026-11-15 ruling). The current pair carries the release version in its
  Authored-By line (`using edcopilot-system-content@<version>`).

## Stop and ask the human

- Either root is not a git repository, or its identity is missing, so a
  "successful" write would leave no commit.
- The working tree is dirty before a writing or committing step.
- A validation error means the rule and the content disagree about intent:
  change the rule deliberately, with its reason, rather than deleting content to
  silence it.
- A fact source is unavailable and the remaining evidence cannot settle a
  factual question.
- A tag is already present with different content, or an old tag would be
  duplicated.
- An update reports a conflict that neither the journal nor Raven clearly
  resolves.
