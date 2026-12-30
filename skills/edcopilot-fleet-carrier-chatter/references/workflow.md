# Fleet-carrier-events workflow and operations reference

One run is one pass of the loop:

**resume and doctor → interview → rules → preview gate → compose → write →
validate → independent review → review gate and push → commit and push both
repos → restart and test.**

The rules file makes repeat runs start from "same as last time": every phase
is pre-filled from the persisted rules and confirmed with the human before
anything is generated. Related references: [`format.md`](format.md),
[`interview.md`](interview.md), [`writing-brief.md`](writing-brief.md),
[`review.md`](review.md), [`lore-sources.md`](lore-sources.md).

## Environment variables

Resolution follows the sibling skills' pattern: this skill's variable first,
then the sibling's, then a documented default. An empty value is as good as an
absent one.

| Variable | Resolution |
|---|---|
| `EDCFC_EDCOPILOT_ROOT` | then `EDCG_EDCOPILOT_ROOT`, then the content config `edcopilot-customization-generator.toml` `[roots].edcopilot` (the `[roots]` table's `edcopilot` key; a relative path resolves against the content root), then `C:/EDCoPilot` |
| `EDCFC_CONTENT_ROOT` | then `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (`cwd`); the content repository's root |
| `EDCFC_STATE_DIR` | then the custom files folder, `<EDCoPilot root>/User custom files`; backups for a non-git runtime folder live under `<state_dir>/backups` |
| `EDCFC_AUTO_COMMIT` | unset or blank → true; `false`/`0`/`no`/`off` (case-insensitive, surrounding whitespace ignored) → false; any other value → true. Gates the runtime-repository commit in `push` when the live SpeechExtensions custom file's folder is a git repository |
| `EDCFC_JOURNAL_DIR` | then `EDCPH_JOURNAL_DIR`, then `EDCG_JOURNAL_DIR`, then `%USERPROFILE%\Saved Games\Frontier Developments\Elite Dangerous` (falling back to `Path.home()` when `USERPROFILE` is unset); surrounding whitespace is ignored and an empty or whitespace-only value counts as absent; the read-only Elite Dangerous journal directory scanned for carrier services — journals are never written |

The content config file lives at
`<content root>/edcopilot-customization-generator.toml`. Its
`[commander].name` is the `prompted_by` fallback when a payload omits
`prompted_by`; a missing, corrupt or blank config reads as absent, never as an
error. Never hardcode a personal path: a machine-specific value belongs in the
environment or in the content config, not in a file this skill writes.

## Paths

| What | Path |
|---|---|
| rules file (this skill's own rules) | `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json` |
| generated family file | `generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt` |
| shared generated README | `generated/README.md` |
| live SpeechExtensions custom file | `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt` |
| shipped SpeechExtensions master file (read-only) | `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt` |
| backups (non-git runtime folder only) | `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` |
| content config | `<content root>/edcopilot-customization-generator.toml` |

The fleet-carrier family has no manifest: the rules file and the family file
are the state, and each block's provenance lives in its attribution comment
lines. The live SpeechExtensions custom file is shared with the station
events, system content and canned-phrases skills and is changed only on an
explicit `edcfc.py push`.

## Rules model

This skill's rules are entirely its own — they are not shared with Space
Chatter. The rules file is one JSON document with fifteen keys in this order:
`replace_shipped`, `target_total`, `target_overrides`, `own_fc_ads`,
`own_fc_chatter`, `themes`, `plots`, `visitor_plots`, `tone`, `visitor_tone`,
`installed_services`, `banned_words`, `lore_sources`, `canon_as_reality`,
`language`:

```json
{
  "replace_shipped": false,
  "target_total": null,
  "target_overrides": [],
  "own_fc_ads": "exclusive",
  "own_fc_chatter": "exclusive",
  "themes": [],
  "plots": [],
  "visitor_plots": false,
  "tone": [
    "Use science-fiction shows and books (for example The Expanse, Firefly, Star Trek and Battlestar Galactica) as inspiration for tone and ideas, but never make direct references, quotations, character or ship name-drops, or crossovers with them."
  ],
  "visitor_tone": [],
  "installed_services": [],
  "banned_words": [],
  "lore_sources": [],
  "canon_as_reality": true,
  "language": "English"
}
```

The example and defaults ship with empty themes, plots, banned words and lore
sources — no suggested plots or creative content are built in. The built-in
defaults are `canon_as_reality: true` (Elite Dangerous canon is literal reality,
never a game) and the default `tone` rule: use science-fiction shows and books
(for example The Expanse, Firefly, Star Trek and Battlestar Galactica) for
inspiration only, never direct references, quotations, name-drops or crossovers.
Themes, plots, further tone, banned words and lore sources come from the human
in the interview.

Each theme has keys in order `name`, `description`, `lore`, `count`, `percent`: unique case-insensitive non-empty `name`, non-empty `description`, string `lore`, and exactly one of `count` (integer >= 0) or `percent` (number greater than 0 and at most 100). Each plot has keys in order `name`, `description`, `lore`, `count`, `percent`, `tags`: the same name, description, lore and count-or-percent rules (unique within `plots`), plus optional `tags`, a list of non-empty glob patterns where `[]` = all owner-side tags when `visitor_plots` is false, all 43 owned tags when true.

Defaults before configuration:

- `replace_shipped` is `false` (supplement EDCoPilot's shipped lines); set it
  `true` to write `REPLACE` as the first content line of every block (the
  global option for the whole family).
- `target_total` is `null` (no default target configured).
- `target_overrides` is an empty list.
- `own_fc_ads` and `own_fc_chatter` are `"exclusive"` (only one tag per set
  is generated; the unselected tag of each own-FC pair has effective target 0).
- `themes` and `plots` are empty lists.
- `visitor_plots` is `false` (plots scope to owner-side tags only; an empty
  plot tag list means all owner-side tags).
- `tone` contains the default sci-fi inspiration rule (science-fiction shows
  and books such as The Expanse, Firefly, Star Trek and Battlestar Galactica
  for inspiration only, never direct references, quotations, name-drops or
  crossovers).
- `visitor_tone` is empty (visitor lines follow the general `tone`).
- `installed_services` is empty (`[]`), leaving owner-side services
  unrestricted (all owner-side officer roles and `fcCaptain` allowed).
- `banned_words` and `lore_sources` are empty lists.
- `canon_as_reality` is `true`.
- `language` is `"English"`.

Load errors (bad JSON, wrong types, corrupt state): the `rules` subcommands
and `validate` print `edcfc: <error>` naming the file (exit 1; `validate`
after any accumulated findings), while `write` and `push` refuse with an
`error:`/`fix:` pair; unknown keys are tolerated and dropped on the next
save. The neutral schema example is
[`assets/rules-example.json`](../assets/rules-example.json).

### Targets

- `target_total`: integer >= 0 or null. The effective target for an owned tag
  is the `count` of the first `target_overrides` entry whose `pattern` matches
  the tag name (case-insensitive `fnmatchcase`, both sides lowercased; the
  list order is its precedence), else `target_total`, except the unselected
  own-FC tag of each pair, which is always 0 regardless of overrides or
  `target_total`. A target of 0 excludes the tag (no block). A configured plan
  requires an effective target for every owned tag (`rules` finding when
  `target_total` is null and a tag has no override).
- `target_overrides`: ordered list of `{"pattern": non-empty string,
  "count": integer >= 0}`; duplicates are allowed, first wins.
- There is no in-place target edit: changing an override count requires
  `edcfc.py rules target-remove <pattern>` then `edcfc.py rules target-add
  <pattern> <count>`, which moves the override to the end of the ordered
  list; because first match wins, re-check precedence when patterns overlap.

### Own-FC pools and modes

The own-carrier social-space tags (`@SocialSpaceChatterAdsOwnFCExclusive`,
`@SocialSpaceChatterAdsOwnFCAdditional`, `@SocialSpaceChatterOwnFCExclusive`
and `@SocialSpaceChatterOwnFCAdditional`) form two controlled pairs: ads
(`own_fc_ads`) and chatter (`own_fc_chatter`). Each pair is **one per set**:
Exclusive and Additional are mutually exclusive and only the selected mode's
tag is generated.

- `own_fc_ads` and `own_fc_chatter` accept only `"exclusive"` or
  `"additional"`; the default is `"exclusive"` and the interview asks the
  human to confirm it before changing to `"additional"`. Persist with
  `edcfc.py rules set own_fc_ads exclusive` (or `additional`) and
  `edcfc.py rules set own_fc_chatter exclusive` (or `additional`).
- In each pair the unselected tag has effective target 0 regardless of
  `target_total` or any matching `target_overrides`: it is excluded and gets
  no block. The selected tag resolves normally through overrides and
  `target_total`.
- `edcfc.py rules targets` shows the unselected tag at target 0.

### Visitor target recommendation

The 30 visitor tags (`*VIP`/`*Wingman`/`*Squadron`/`*Faction`/`*Standard`)
are more generic than the owner-side events. We recommend 5 phrase lines for
the 30 visitor tags; this is interview guidance, not a hard-coded target (the
rules model keeps exact configured targets). Show the human how to persist
it: set the default with `edcfc.py rules set target_total 5`, then give the
owner-side events their own counts with
`edcfc.py rules target-add "FleetCarrierOwner*" <n>` and
`edcfc.py rules target-add "SocialSpaceChatter*OwnFC*" <n>` (or add explicit
per-tier or per-tag visitor overrides), and confirm the plan with
`edcfc.py rules targets`.

### Themes and theme balance

Every line belongs to a theme. The theme balance allocates the plan's total
phrase lines — the sum of all owned tags' effective targets — across the
themes.

- All themes must use a single kind: all `count` (weights are counts) or all
  `percent` (weights are percents). Themes must not mix count and percent
  allocation: mixed kinds are a `rules` finding, because unlike the shared
  station-events rules there is no `total_conversations` to convert with. The
  weight sum must be greater than zero.
- Quota = `floor(total * share)` with the leftover distributed one each by
  largest fractional remainder (ties in declaration order), summing exactly to
  `total`.

### Plots, quotas and scope

- Each plot: unique case-insensitive non-empty `name`, non-empty
  `description`, string `lore`, exactly one of `count` (integer >= 0) or
  `percent` (number greater than 0 and at most 100), and optional `tags`
  (list of non-empty glob patterns; `[]` = all owner-side tags when
  `visitor_plots` is false, all 43 owned tags when `visitor_plots` is true).
- A line carries at most one plot; unplotted lines are allowed; every line
  still has a theme. Plot quotas are shares of total phrase lines: a `count`
  plot's quota is its count; a `percent` plot's quota is
  `floor(total * percent / 100)`. Mixed count/percent plots are allowed.
- Plan quotas may cover only part of the set: the rest of the lines are
  unplotted.
- Plot checks (`edcfc.py rules targets` findings): invalid name, description,
  amount or tag pattern, duplicate plot names, the sum of all plot quotas
  being more than the total phrase lines (or, when `visitor_plots` is false,
  more than the owner-side scope budget: the sum of the owner-side tags'
  effective targets), a tag-scoped plot that matches no
  owned tag, a plot tag scope that matches visitor tags while `visitor_plots`
  is false (`plot ... tag scope matches visitor tag(s) but visitor_plots is
  false`), or a tag-scoped plot whose quota exceeds its scope budget (the
  sum of effective targets of the tags matching any of its patterns). A plot
  with quota 0 is allowed. A plot with empty `tags` applies to all owner-side
  tags when `visitor_plots` is false, and to all 43 owned tags when
  `visitor_plots` is true.

### Visitor plots

`visitor_plots` controls whether plot tag scopes may match visitor tags and
defaults to `false`.

- When `visitor_plots` is false (the default), plots belong to the owner-side
  events: plot tag scopes may match only owner-side tags (the 9 owner events
  and the 4 own-FC social events). An empty plot `tags` list means all
  owner-side tags (not all 43). A plot tag pattern matching any visitor tag is
  a `rules targets` finding: `plot '<name>' tag scope matches visitor tag(s)
  but visitor_plots is false`, with the fix "set visitor_plots true (edcfc.py
  rules set visitor_plots true) or scope the plot to
  FleetCarrierOwner*/SocialSpaceChatter*OwnFC* tags".
- When `visitor_plots` is true, visitor tags may be plot-scoped as well; an
  empty plot `tags` list uses the whole phrase total as its scope budget and
  all 43 owned tags are available (the original all-tags behaviour).
- Persist with `edcfc.py rules set visitor_plots true` or
  `edcfc.py rules set visitor_plots false`. The interview asks whether
  visitor-specific plots are wanted, with the recommendation no.
- Visitor events use the general universe themes and lore rather than the
  owner's carrier plots by default.

### Visitor tone

`visitor_tone` is a list of non-blank strings, empty by default. The
interview asks whether other commanders' carriers should be all business,
include humour, or other elements; persist with
`edcfc.py rules list-set visitor_tone <item> ...` (no items clears the
list). When `visitor_tone` is empty, visitor lines follow the general `tone`;
when set it also guides visitor lines alongside the general themes and lore of
the Elite Dangerous universe.

### Installed carrier services

`installed_services` is the human-confirmed list of service tokens installed
on the commander's own carrier (the 14 service role↔token pairs are in
[`format.md`](format.md)); the default is `[]`. Empty `installed_services`
means unrestricted: the human has not restricted services, so all owner-side
officer roles, voices and tokens and `fcCaptain` are allowed as before.

- A non-empty list restricts owner-side tags only (`@FleetCarrierOwner*` and
  `@SocialSpaceChatter*OwnFC*`): service tokens and voices outside the
  confirmed list — including `fcCaptain` when `fccaptain` is not confirmed —
  are removed from the allowed token and voice sets after the
  master observation unions (live master observations cannot re-add them); a
  disallowed officer token or voice surfaces as `token_unknown` or
  `voice_unknown`. Visitor tags are unaffected.
- Items must be service tokens (accepted case-insensitively; blank or unknown
  items are a `rules` finding in `rules targets`, `validate` and `write`).
- Persist the confirmed tokens with
  `edcfc.py rules list-set installed_services <token> ...`; no items clears
  the list and returns to unrestricted.
- Detection comes from the journals via `edcfc.py carrier-services` (read-only;
  it never writes the rules file). The interview shows the detected services
  to the human, asks them to confirm or correct the list, and persists the
  confirmed tokens; never silently trust the journals.

### Migration from older rules files

An older ten-key rules file (without `own_fc_ads`, `own_fc_chatter`,
`visitor_plots` or `visitor_tone`) still loads: the missing keys inherit the
defaults — `own_fc_ads`/`own_fc_chatter` `"exclusive"`, `visitor_plots`
false, `visitor_tone` empty — and unknown keys are dropped on the next save. A
rules file without `installed_services` will inherit `[]` (unrestricted); confirm
the services with the human and persist them with
`edcfc.py rules list-set installed_services <tokens...>`.

The unselected own-FC tag is target 0, so an existing family file that still
contains the unselected tag's blocks surfaces the normal target-0 `count_tag`
finding and the top-up conflict path: never trim; stop and ask the human to
choose either a full rewrite or adjusted rules targets (for example set the
matching mode with `edcfc.py rules set own_fc_ads additional`), then
continue. A rules file whose plots target visitor tags fails
`edcfc.py rules targets` until the human sets `visitor_plots true` or rescopes
the plots to owner-side tags. Existing visitor-tag lines that use officer
roles or `fcCaptain` (allowed before the refactor) now fail `validate` as
`voice_unknown` or `token_unknown` and must be rewritten to the visitor
voices and tokens. An existing plot with empty `tags` whose quota exceeded
the new owner-side budget now fails `exceeds its scope budget` until the
human sets `visitor_plots true` or rescopes the plot.

`edcfc.py rules targets` prints the per-tag target table, the theme balance
(per-theme phrase quotas, then the themed total), then the plot balance
(per-plot quota and its tag scope, then the plotted total), or exits 1 with
aggregated `error:`/`fix:` findings. The plot balance prints the quota and
tag scope but not the scope budget; to check headroom, sum the per-tag
targets of the matching tags from the per-tag table (the command itself
enforces the scope budget).

**Balance is a planning and review rule.** Theme and plot balance is a
planning and review rule, not a validator finding: the SpeechExtensions file
format has no per-line theme or plot field, so `validate`/`write` do not check
theme or plot quotas. The interview, preview gate, writing brief and
independent reviewer use the quotas from `rules targets`; plot scope and
theme/plot balance are reviewer judgement.

## Commands and exit codes

Uniform exit codes: **0 success, 1 refused/findings, 2 usage error** (a usage
error's message goes to stderr, so stdout stays parseable). Run commands from
the content root as `python <skill-dir>/scripts/edcfc.py <command>`.

| Command | What it does | Exit codes |
|---|---|---|
| `edcfc.py doctor` | environment and path checks: `python` (3.14+), `content root` writable, `edcopilot root`, `custom files folder`, `runtime repo` (OK git + auto-commit on/off, or WARN non-git backups), `speech extensions master` (WARN missing), `rules` (WARN missing, FAIL corrupt with a `fix:` hint), `generated` (WARN missing), `speech extensions live` (WARN missing). `OK`/`FAIL` lines carry indented `fix:` hints under `FAIL`; bare `WARN` lines never move the exit code | 0 all pass, 1 any `FAIL` |
| `edcfc.py carrier-services` | reads the journal directory (read-only; journals are never written and the rules file is never touched) and prints the detected FleetCarrier service state: `edcfc: carrier: ...`, `edcfc: installed services: ...`, `edcfc: not installed: ...`, `edcfc: installed tokens: ...`; or `edcfc: no fleet carrier services found in journals: <journal_dir>` | always exits 0 (query command; usage errors still exit 2) |
| `edcfc.py rules show` | prints the rules JSON in schema order (indent 2), defaults when missing | 0, 1 corrupt rules |
| `edcfc.py rules set <key> <value>` | sets one scalar key: `replace_shipped`, `target_total`, `own_fc_ads`, `own_fc_chatter`, `visitor_plots`, `canon_as_reality` or `language`; `own_fc_ads`/`own_fc_chatter` accept only `exclusive` or `additional` (case-insensitive input stored lowercase); `visitor_plots` takes true/false like `replace_shipped`; other keys are usage errors; creates the file from defaults when missing; saves atomically; prints `edcfc: <key> = <json value>` | 0 success, 1 range/blank/mode refusal, 2 type/unknown-key usage |
| `edcfc.py rules list-set <key> [<item> ...]` | replaces `tone`, `visitor_tone`, `installed_services`, `banned_words` or `lore_sources`; no items clears the list (for `installed_services`, clearing returns to unrestricted); blank items are refused; `installed_services` items are persisted as given (whitespace-stripped) and not validated by `list-set` itself — invalid items surface later as a `rules` finding in `rules targets`, `validate` and `write` | 0 success, 1 refusal, 2 unknown-key usage |
| `edcfc.py rules target-add <pattern> <count>` | appends a target override (`count` is a non-negative integer); prints `edcfc: target override: <pattern> = <count>` | 0 success, 1 blank pattern or negative count, 2 non-integer count usage |
| `edcfc.py rules target-remove <pattern>` | removes the first target override matching the pattern exactly | 0 success, 1 unknown pattern |
| `edcfc.py rules targets` | prints the resolved per-tag target table (`edcfc: <tag>: <target> (override: <pattern>)` or `(default)`, then `edcfc: <N> tag(s), <M> phrase(s)`; unselected own-FC tags show target 0), the theme balance (`edcfc: theme <name>: <quota> phrase(s) (count N)` or `(percent P)`, then `edcfc: themed phrases: <sum>/<phrase_total>`) and the plot balance (`edcfc: plot <name>: <quota> phrase(s) (...); tags: <patterns>`, then `edcfc: plotted phrases: <sum>/<phrase_total>`), or aggregated `error:`/`fix:` findings for target or balance problems, including a visitor-scoped plot while `visitor_plots` is false (a corrupt rules file instead prints `edcfc: <error>` and exits 1) | 0 clean balanced plan, 1 incomplete/invalid |
| `edcfc.py rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | adds a theme (count or percent required); prints `edcfc: added theme: <name>` | 0 success, 1 duplicate/blank/range, 2 usage |
| `edcfc.py rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>]` | edits a theme in place (at least one option required; `--count` clears percent, `--percent` clears count) | 0 success, 1 unknown/blank/range, 2 usage |
| `edcfc.py rules theme-remove <name>` | removes a theme by case-insensitive name | 0 success, 1 unknown |
| `edcfc.py rules plot-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>] [--tag <pattern>]...` | adds a plot; repeatable `--tag` sets tag scope (omitted = all owner-side tags by default; `visitor_plots` true: all tags) | 0 success, 1 duplicate/blank/range, 2 usage |
| `edcfc.py rules plot-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>] [--tag <pattern>]... [--all-tags]` | edits a plot in place (at least one option required); `--tag` replaces the scope, `--all-tags` clears it; both together are a usage error | 0 success, 1 unknown/blank/range, 2 usage |
| `edcfc.py rules plot-remove <name>` | removes a plot by case-insensitive name | 0 success, 1 unknown |
| `edcfc.py status` | five prose lines: `content root`, `edcopilot root`, `rules`, `generated`, `live` (see Status and doctor) | always exits 0 |
| `edcfc.py content` | one JSON document: `present`, `family_path`, `blocks` (`tag`, `lines` with `REPLACE` excluded, `provenance`) and per-tag `tags` phrase counts; missing = `present: false`; attribution/parse findings refuse on stderr, exit 1, no JSON | 0, 1 corrupt/unparseable, 2 usage |
| `edcfc.py validate [--live]` | validates the generated family file (default) or the live attributed blocks (`--live`); findings print as `error:`/`warning:` lines on stderr; exit 1 on any error; silent on success (exit 0, no findings); `--live` ignores other tags and lines and reports owned-tag foreign live blocks as `tag_conflict`, and does not require owned tags absent from live. `--live` against old live blocks can legitimately report `replace_missing`/`replace_unexpected` or count mismatches after a rule change until the next push replaces them: validate the generated family first, push, then re-run `validate --live` | 0 clean (warnings do not fail), 1 error findings, 2 usage |
| `edcfc.py write --payload <file\|->` | validates the complete tag-block payload against the rules, renders the attribution pair + `@Tag` + optional `REPLACE` + lines, validates the rendered content, writes the family file atomically and refreshes `generated/README.md`; invalid payloads write nothing; prints `edcfc: wrote <N> tag block(s), <M> phrase(s); file: <path>` | 0 success, 1 refusal, 2 usage |
| `edcfc.py push [--co-author <value>]` | re-validates the family file (any error finding or invalid/missing rules refuses before write, backup or commit), then surgically reconciles the blocks into the live `EDCoPilot.SpeechExtensions.Custom.txt` | 0 success, 1 refusal, 2 usage |
| `edcfc.py version` | prints `4.0.0` | 0 |

### Journal scanning and `carrier-services` output

`edcfc.py carrier-services` scans the `Journal.*.log` files in the journal
directory (env chain above, default
`%USERPROFILE%\Saved Games\Frontier Developments\Elite Dangerous`) and prints
the detected FleetCarrier service state. The scan is read-only: journals are
never written and the rules file is never touched. Scanner notes:

- The latest `CarrierStats` per `(CarrierID, CarrierType)` by timestamp is
  kept; the latest `CarrierStats` with `CarrierType` `FleetCarrier` (the
  commander's own carrier) is chosen. `SquadronCarrier` and other types are
  ignored.
- The chosen stats' `Crew` list seeds installed flags (`Activated` true) and
  crew names in canonical service order; later `CarrierCrewServices` events
  for the same carrier are replayed by `CarrierID` (in timestamp/journal
  order, only after the chosen stats timestamp). `CarrierType` is optional
  when present: real events carry no `CarrierType`, and an event that does
  carry one must match the chosen type. `Activate`/`Resume` mark the service
  installed, `Deactivate` marks it uninstalled, `Replace` updates the crew
  name; unknown operations are ignored.
- Malformed or non-object lines and unreadable files are skipped; a missing
  journal directory or no `FleetCarrier` stats reports not found (never an
  exception).

Output (found, exit 0):

- `edcfc: carrier: <name> (<callsign>, FleetCarrier <carrier_id>)`
- `edcfc: installed services: <Role> (<token>, <CrewName>), ...` (installed
  roles in canonical order; the crew name is omitted inside the parens when
  absent)
- `edcfc: not installed: <Role>, <Role>, ...` (`none` when all installed)
- `edcfc: installed tokens: <token>, <token>, ...`

Output (not found, exit 0):
`edcfc: no fleet carrier services found in journals: <journal_dir>`. The
interview then asks the human which services are installed. The scan is
detection only: the confirmed list is persisted by the interview with
`edcfc.py rules list-set installed_services <tokens...>`; never silently trust
journals.

## Write payload

The payload is the **complete content set** for the family file (top-up is
assembled by the agent from `edcfc.py content` output plus new lines):

```json
{
  "blocks": [
    {
      "tag": "FleetCarrierOwnerWelcome",
      "lines": [
        "[<stationname>] Control to <fcCaptain>, looks like the boss is paying us a visit.[<fcCaptain>] Copy that Control.[<fcCaptain>] Ah Commander <cmdrname>, welcome home."
      ],
      "provenance": {
        "prompted_by": "CMDR Example",
        "model": "provider/model",
        "thinking_level": "high"
      }
    }
  ],
  "provenance": {
    "prompted_by": "CMDR Example",
    "model": "provider/model",
    "thinking_level": "high"
  }
}
```

- Each block: non-empty `tag` naming one of the 43 owned tags, a non-empty
  `lines` list of non-empty strings (blank-after-strip lines, embedded CR/LF,
  lines starting with `<!--` and lines starting with `@` are rejected), and an
  optional per-block `provenance`; top-level `provenance` is the fallback for
  blocks lacking their own.
- Every block needs effective provenance with non-empty `model` and
  `thinking_level`; `prompted_by` falls back to the content config's
  `[commander].name`, then `unknown`. Values are normalised: each CR and LF
  becomes a space, the value is stripped, and a blank value reads `unknown`.
- The writer rejects duplicate tag blocks, unknown tags, and blocks whose tag
  has effective target 0. A block missing for a positive target and a count
  mismatch are `count_tag` findings via the content validation; an owned tag
  with no configured target is a `rules` finding (`no effective target for
  tag ...`). Unknown payload keys are ignored (forward compatible). Errors
  are aggregated as `error:`/`fix:` pairs.
- `lines` are phrase lines only; the writer inserts `REPLACE` as the first
  content line of every block when `rules.replace_shipped` is true. `write`
  renders attribution pair + `@Tag` + (optional `REPLACE`) + lines per block
  in the payload's tag order, validates the rendered text with the same
  validator as `validate`, writes the family file atomically (UTF-8 without
  BOM, preserving the existing family file's dominant newline; a new file
  uses `os.linesep`), and refreshes `generated/README.md` byte-identically.
  There is no manifest for this family.

## Write, push, surgical merge and runtime deploy

`edcfc.py push --co-author "<value>"` re-validates the family file first; any
error-level finding (or invalid/missing rules) refuses before any write,
backup or commit. The live target is `<EDCoPilot root>/User custom
files/EDCoPilot.SpeechExtensions.Custom.txt`; its folder is the runtime
repository when a `.git` entry sits directly in it (no parent-directory
search).

**Surgical reconciliation** of the owned tags:

- Family block for an owned tag whose live tag block is absent → append the
  block (attribution pair, tag line, optional `REPLACE`, lines) at EOF.
- Family block for an owned tag whose live tag block carries this skill's
  attribution pair → replace the live region (the two attribution comment
  lines directly above the tag line, the tag line and its content lines up to
  the first blank line, next `@` line, comment line, or EOF) in place with the
  family rendering.
- An owned tag with an existing live block **without** this skill's
  attribution → refuse (`error:`/`fix:` naming the tag and the line), leaving
  live untouched; the user resolves the conflict (manual edit or another
  skill's block). The same refusal applies when an owned-tag live block lacks
  the attribution entirely.
- A duplicate live block attributed to this skill for the same owned tag →
  refuse (`error:`/`fix:` naming the tag, the duplicate line and the first
  line), leaving live untouched; the user removes one duplicate block by hand.
- An owned tag with a block attributed to this skill in live but absent from
  the family file (target 0) → remove that block's owned region and collapse
  the blank separation at the removal site, because the family file is this
  skill's complete set for the owned tags.

The owned region replaced or removed for a live owned tag is precise: it
starts at the two attribution comment lines directly above the tag line (the
validated pair — the last two lines of a consecutive comment run when other
comments sit above it), includes the tag line and its content lines, and stops
at the first blank line, the next `@` line, the next comment line, or EOF.
That matches the parser's block boundary: a blank line closes a block, so a
loose content line after a blank line is outside any block and outside the
owned region; a user comment placed directly above the attribution pair is
also outside the owned region. Both are preserved verbatim.

Every other line — edcsc station-events blocks, edcg's `System-Colonization`
blocks, edcph's `NPC-Phrases` blocks, user header, user-defined tokens,
foreign comments outside the owned attribution pair, loose content lines after
a blank line, and blank lines outside the owned region — is preserved
verbatim. "Preserved verbatim" means their content/lines are preserved, not
mixed line-ending bytes: the dominant newline policy normalises line-ending
style across the rebuilt live file (including foreign lines). Output is
UTF-8 without BOM; writes are atomic (temp sibling + `os.replace`).

If the reconciled result equals the current live bytes → no-op: no write, no
backup, no commit, exit 0, and the CLI prints `edcfc: live fleet-carrier
blocks already up to date (<N> block(s)); no backup or commit`.

**Runtime repository** (live folder is git-backed), same contract as the
sibling pushes:

- A dirty runtime tree refuses before writing (`git status --porcelain
  --untracked-files=all` non-empty: commit, stash or remove those changes
  first; push stages only the live file and never sweeps unrelated changes).
- With auto-commit on, `--co-author` is required and must be a single line
  with no CR/LF; its value is the trailer text after `Co-authored-by: `, e.g.
  `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`.
- The live file is written atomically and committed alone with subject
  `feat: deploy fleet carrier events custom file`, a blank line, then
  `Co-authored-by: <value>`. No timestamped backup is made there: git history
  is the rollback.
- A failed stage or commit restores the previous live bytes (or removes a
  newly created live file), unstages the live path best-effort, and refuses.
- With `EDCFC_AUTO_COMMIT` set to `false`/`0`/`no`/`off` (case-insensitive),
  push writes the live file without committing, leaving the runtime
  repository dirty for the agent to commit and push manually.
- The `edcfc` scripts are stdlib-only Python; push calls `git` via stdlib
  `subprocess` (argument lists only). `git` must be on `PATH` and the runtime
  repository needs `git user.name` and `user.email`. The scripts never commit
  the content repository.

**Non-git runtime folder:** if the existing live file is non-empty, push backs
up its exact bytes (BOM and newlines included) to
`<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`
(UTC, same-second collision suffix `-1`, `-2`, ...), then writes atomically; a
missing or 0-byte live file is not backed up.

**Push output lines:**

- `edcfc: pushed <N> tag block(s); runtime commit: <short-sha>`
- `edcfc: pushed <N> tag block(s); auto-commit disabled: commit the live file
  in the runtime repository`
- `edcfc: pushed <N> tag block(s); backup: <path>`
- `edcfc: pushed <N> tag block(s); no previous live content to back up`
- `edcfc: live fleet-carrier blocks already up to date (<N> block(s)); no
  backup or commit`

### Top-up preconditions and provenance ruling

**Top-up preconditions (never trim).** Read `edcfc.py content` first; every
existing block's tag must have an effective target at least its existing line
count, and tags with target 0 must have no existing block. If existing content
exceeds a target or a target became 0 (or a tag was removed from the rules),
do not delete lines: stop and ask the human to choose either a full rewrite or
adjusted rules targets, then continue. Never trim.

**Top-up provenance ruling.** A block carried over unchanged keeps its parsed
provenance from `edcfc.py content`; a block whose content changed (lines
added, removed or edited) is stamped with the current payload's provenance,
because the attribution pair is a retrospective record of the model that last
wrote that block. Adding lines to an existing tag block therefore makes it a
modified block that takes the current session's provenance; untouched blocks
keep theirs. A block whose attribution pair is missing or unparseable is a
parser finding (`attribution_missing` or `attribution_invalid`): `content`
refuses — it prints the findings on stderr and exits 1 with no JSON, as does
the rest of the family parser. Repair the attribution pair (the exact two-line
form naming this skill) or do a full rewrite; a top-level payload `provenance`
never stamps blocks it did not author. `content` reads only the family file,
not the rules; a corrupt rules file makes the `rules` subcommands and
`validate` print `edcfc: <error>` naming the file (exit 1; `validate` after
any accumulated findings), while `write` and `push` refuse with an
`error:`/`fix:` pair naming the file.

## Newline, BOM and encoding policy

- Output is UTF-8 without BOM. Every read (family, live, master, rules,
  payload file) uses `utf-8-sig`, so a BOM on input is tolerated rather than
  diagnosed. Bytes that are not valid UTF-8 are the error `encoding`.
- Content lines are printable ASCII (`0x20`-`0x7E`); attribution comment lines
  may carry the 🤖 emoji. Windows newlines (CRLF) and LF input are both read;
  the family writer preserves the existing family file's dominant newline (a
  new file uses `os.linesep`), and push preserves the live file's dominant
  newline (`os.linesep` when the live file is missing). The dominant newline
  policy normalises line-ending style across the rebuilt file (including
  foreign lines in live); "preserved verbatim" means their content/lines are
  preserved, not mixed line-ending bytes.
- The rules JSON file is written atomically, UTF-8 without BOM, with LF line
  endings and schema key order.

## EDCoPilot closed for push, restart and test

EDCoPilot loads the SpeechExtensions custom file at startup. EDCoPilot must
be closed before `edcfc.py push` writes the live file; closing it is the
user's action. Ask the user to close EDCoPilot before running `edcfc.py push`,
and ask them to restart EDCoPilot afterwards so the new fleet carrier events
load.

After the push, commit the content repository and push both repositories'
commits to their remotes: the content repository's commit and, when the
runtime folder is git-backed, the runtime repository's commit (if
`EDCFC_AUTO_COMMIT` was off, commit and push the runtime live file manually).

Then ask the user to run the in-game test: test fleet carrier events in game
(the in-game test gate) and confirm the lines are heard at a fleet carrier
before calling the run complete. If something is wrong, `edcfc.py validate
--live` checks the deployed file. Roll back through the runtime repository's
git history when the runtime folder is git-backed (push made no backup there);
in a non-git folder, the backup under `<state_dir>/backups/` holds the previous
non-empty bytes for a rollback.

## Git flow

There are two repositories:

- the **content repository** (the content root): this skill's rules file under
  `context/fleet-carrier-events/*`, the generated family file
  `generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`, and
  the refreshed `generated/README.md`;
- the **runtime deployed-output repository**:
  `<EDCoPilot root>/User custom files`, when that folder itself is a git
  repository tracking the live custom files (detected by a `.git` entry
  directly in the folder; no parent search).

**Content repository.** This commit/push step applies when the content root
is a git repository; if the content root has no `.git`, skip the content
commit and push (the generated artifacts are still written) and note it in
the handoff. After a write or push that changed them, the agent
commits `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`,
`generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt` and the
refreshed `generated/README.md`, using a conventional subject such as
`feat: fleet carrier chatter — <summary>` or
`fix: fleet carrier chatter — <summary>`, and ends the commit message with the
single attribution trailer in the final paragraph separated by one blank line:
`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. Never commit the live SpeechExtensions custom file or the backups under `<state_dir>/backups/` to the content repository. Push the content repository's commits to its remote.

**Runtime deployed-output repository.** When the live folder is git-backed,
`edcfc.py push --co-author "<value>"` commits the changed live file there with
subject `feat: deploy fleet carrier events custom file`, a blank line, then
`Co-authored-by: <value>`. No timestamped backup is made there: git history
is the rollback. The runtime tree must be clean before push, the backups
directory is never staged or committed, and with `EDCFC_AUTO_COMMIT=false`
the agent commits and pushes the live file manually. After the push, push the
runtime repository's commit to its remote.

## Status and doctor

- `edcfc.py status` always exits 0 and prints five prose lines: `content
  root`, `edcopilot root`, `rules` (`not configured`, `invalid` with the first
  problem, or `configured` with tag(s)/override(s)/theme(s)/plot(s) counts and
  `replace`/`supplement`), `generated` (`missing`, `invalid` with the first
  problem, or `<N> tag(s), <M> phrase(s)`), and `live` (`missing`, `in sync
  with generated (<N> block(s))`, or `differs from generated`, comparing the
  skill's attributed blocks in live with the family rendering). Corrupt rules,
  invalid generated files and unreadable or conflicting live content are
  reported in their line, never an exception.
- `edcfc.py doctor` prints one line per check: `OK  label: detail` or `FAIL
  label: detail` with an indented `fix:` hint under failures, plus bare `WARN`
  lines for optional files. Checks: `python` (3.14+), `content root`
  (writable), `edcopilot root`, `custom files folder`, `runtime repo` (OK git
  + auto-commit on/off, or WARN non-git backups under `<state_dir>/backups`),
  `speech extensions master` (WARN missing), `rules` (WARN missing, FAIL
  corrupt with a `fix:` hint), `generated` (WARN missing), `speech extensions
  live` (WARN missing). Any FAIL exits 1; bare WARN lines never move the exit
  code.
