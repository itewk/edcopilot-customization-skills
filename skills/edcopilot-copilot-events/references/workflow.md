# Copilot-events workflow and operations reference

One run is one pass of the loop:

**resume and doctor → interview → rules → preview gate → compose → write →
validate → filter report → independent review → review gate and push → commit
and push both repos → restart and test.**

Each personality profile is one rules file; repeat runs start from "same as
last time" because every interview phase is pre-filled from the persisted
rules and confirmed with the human before anything is generated. Run commands
from the content root as
`python <skill-dir>/scripts/edcpe.py [--profile <slug>] <command>`; the
root-level `--profile <slug>` option goes before the command (for example
`python <skill-dir>/scripts/edcpe.py --profile grumpy-sailor rules show`).
Related references: [`audit.md`](audit.md), [`format.md`](format.md),
[`interview.md`](interview.md), [`writing-brief.md`](writing-brief.md),
[`review.md`](review.md), [`lore-sources.md`](lore-sources.md).

## Environment variables

Resolution follows the sibling skills' pattern: this skill's variable first,
then the sibling's, then a documented default. An empty value is as good as an
absent one.

| Variable | Resolution |
|---|---|
| `EDCPE_CONTENT_ROOT` | then `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (`cwd`); the content repository's root |
| `EDCPE_EDCOPILOT_ROOT` | then `EDCG_EDCOPILOT_ROOT`, then the content config `edcopilot-customization-generator.toml` `[roots].edcopilot` (the `[roots]` table's `edcopilot` key; a relative path resolves against the content root), then `C:/EDCoPilot` |
| `EDCPE_STATE_DIR` | then the custom files folder, `<EDCoPilot root>/User custom files`; backups for a non-git runtime folder live under `<state_dir>/backups` |
| `EDCPE_AUTO_COMMIT` | unset or blank → true; `false`/`0`/`no`/`off` (case-insensitive, surrounding whitespace ignored) → false; any other value → true. Gates the runtime-repository commit in `push` when the live SpeechExtensions custom file's folder is a git repository |
| `EDCPE_PROFILE` | profile slug override (surrounding whitespace trimmed; blank counts as absent); the root `--profile` flag wins over it |

The content config file lives at
`<content root>/edcopilot-customization-generator.toml`. Its
`[commander].name` is the `prompted_by` fallback when a payload omits
`prompted_by`; a missing, corrupt or blank config reads as absent, never as an
error. Never hardcode a personal path: a machine-specific value belongs in the
environment or in the content config, not in a file this skill writes.

## Paths

| What | Path |
|---|---|
| profile rules | `<content root>/context/copilot-events/profiles/<slug>.json` |
| active profile pointer | `<content root>/context/copilot-events/active.txt` |
| generated family | `<content root>/generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt` |
| shared generated README | `<content root>/generated/README.md` |
| live SpeechExtensions custom file | `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt` |
| shipped SpeechExtensions master (read-only) | `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt` |
| backups (non-git runtime folder only) | `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` |
| content config | `<content root>/edcopilot-customization-generator.toml` |

The copilot-events family has no manifest: the rules file and the family file
are the state, and each block's provenance lives in its attribution comment
lines. The live SpeechExtensions custom file is shared with the station
events, system content, canned-phrases and fleet-carrier skills and is changed
only on an explicit `edcpe.py push`.

## Profiles and profile resolution

Each personality profile is one JSON rules file. A profile slug is 1-48
lowercase letters, digits and hyphens with no leading or trailing hyphen:

`^[a-z0-9](?:[a-z0-9-]{0,46}[a-z0-9])?$`

A profile is created with `edcpe.py profile new <slug> [--label <text>]` (from
the default rules; it becomes active when no active pointer exists), listed
with `edcpe.py profile list` (the active one is marked `*` and the label is
shown), and selected with `edcpe.py profile use <slug>` (the active pointer is
written atomically).

**Resolution precedence** for every profile-aware command: the root-level
`--profile <slug>` flag, then `EDCPE_PROFILE`, then the active pointer
(`context/copilot-events/active.txt`), then the sole existing profile when
exactly one exists. Otherwise the command refuses with an `error:`/`fix:`
pair (for example "no active profile" / "create one with: edcpe.py profile new
<slug>, or pass --profile <slug>"). An invalid or missing profile refuses with
an `error:`/`fix:` pair too.

## Rules model

Each profile's rules file is one JSON document with **twelve keys** in this
order: `label`, `personality`, `tone`, `themes`, `filters`, `target_total`,
`target_overrides`, `replace_shipped`, `banned_words`, `lore_sources`,
`canon_as_reality`, `language`:

```json
{
  "label": "",
  "personality": [],
  "tone": [],
  "themes": [],
  "filters": [],
  "target_total": 5,
  "target_overrides": [],
  "replace_shipped": false,
  "banned_words": [],
  "lore_sources": [],
  "canon_as_reality": true,
  "language": "English"
}
```

The neutral schema example is
[`assets/rules-example.json`](../assets/rules-example.json); it is the
defaults document above, with no suggested themes, filters or creative content
built in.

Defaults before configuration:

- `label` is `""` (the display name; `""` falls back to the slug in prose).
- `personality` is empty (required non-empty in a configured plan: a `rules`
  finding when empty). It is a list of non-empty statements describing Edie's
  character, style, relationship to the commander and quirks. Edie's spoken
  name is not hardcoded: use the `<shipAIName>` token, which EDCoPilot fills
  from Settings - Ship AI Personality (CoPilot Name(s)); `<Commander>`,
  `<cmdraddress>` and `<cmdrname>` come from the same settings panel.
- `tone` is empty (optional style/limits guidance, a list of non-empty
  strings).
- `themes` is empty (no themes are configured). Each theme has keys in order
  `name`, `description`, `lore`, `count`, `percent`: unique case-insensitive
  non-empty `name`, non-empty `description`, string `lore`, and exactly one
  of `count` (integer >= 0) or `percent` (number greater than 0 and at most
  100). Every phrase line belongs to one theme.
- `filters` is empty. Each filter has keys in order `name`, `count`, `percent`:
  the name is one of the 21 canonical wiki filters (input matched
  case-insensitively and stored canonical), unique; exactly one of `count`
  (integer >= 0) or `percent` (number greater than 0 and at most 100); count
  and percent entries may mix across filters. A filter not in the list has
  quota 0 and must not appear in content.
- `target_total` is `5` (an integer >= 0; the default number of phrase lines
  per owned tag; capped at 2 for the five short tags; see Targets).
- `target_overrides` is an empty list. Each override has keys in order
  `pattern`, `count`: `pattern` is a non-empty glob over owned tag names
  (case-insensitive `fnmatchcase`, both sides lowercased; a leading `@` is
  stripped from the pattern on input), `count` is an integer >= 0. The list is
  ordered and the first match wins; a count of 0 excludes the tag or glob
  group. Every owned tag must have an effective target when the plan is
  complete (a `rules` finding aggregates missing tags).
- `replace_shipped` is `false` (supplement EDCoPilot's shipped lines); set it
  `true` to write `REPLACE` as the first content line of every block (the
  global option for the whole profile).
- `banned_words` and `lore_sources` are empty lists of non-empty strings.
- `canon_as_reality` is `true` (Elite Dangerous canon is literal reality, never
  a game).
- `language` is `"English"` (a non-empty string).

Load errors (bad JSON, wrong types, corrupt state) are refusals: the rules
subcommands and `validate` print `edcpe: <error>` naming the file (exit 1;
`validate` after any accumulated findings), while `write` and `push` refuse
with an `error:`/`fix:` pair. Unknown keys are tolerated and dropped on the
next save.

### Targets

The effective target for an owned tag is the `count` of the first
`target_overrides` entry whose `pattern` matches the tag name
(case-insensitive `fnmatchcase`, both sides lowercased; list order is
precedence), else `target_total` capped at 2 for the five short
name/address/acknowledgement tags: `DefaultCommanderAddress`,
`AdditionalCommanderAddressMale`, `AdditionalCommanderAddressFemale`,
`AdditionalCommanderAddressNonGender` and `ConfirmedCommander`. The built-in
cap only bites when `target_total` is an integer greater than 2: `target_total`
0 still excludes a tag (no block), 1 gives 1 and null gives null, and an
explicit user override for the tag (including a broad pattern such as `*`)
wins uncapped. A configured plan requires an effective target for every owned
tag (`rules` finding when `target_total` is null or unset and a tag has no
override). `edcpe.py rules target-add <pattern> <count>` appends an override;
`edcpe.py rules target-remove <pattern>` removes the first exact match.

The 2-line cap is built in and applies to existing profiles too, not only new
profiles: an existing profile whose generated blocks already hold 5 lines for
one of these short tags needs an explicit override at 5 (for example
`edcpe.py rules target-add ConfirmedCommander 5`) to keep them, because top-up
never trims. A user override always wins uncapped.

`edcpe.py rules targets` also prints advisory `warning:` lines on stderr for a
high repetition risk: when any tag requests more than 8 lines and there are no
filter registers carrying lines (no planned filter line) or fewer than 4
variation sources (filter registers with lines + themes + personality
statements). Warnings are not errors: the table still prints and the command
still exits 0.

### Themes and theme balance

Every line belongs to a theme. The theme balance allocates the plan's total
phrase lines — the sum of all owned tags' effective targets — across the
themes.

- All themes must use one kind: all counts or all percents. Mixed kinds are a
  `rules` finding. The weight sum must be greater than zero.
- Quota = `floor(phrase_total * weight / weight_sum)` with the leftover
  distributed one each by largest fractional remainder (ties in declaration
  order), so the quotas sum exactly to the phrase total.

### Filter plan and filter balance

- Each planned filter's planned lines = its `count`, or
  `floor(phrase_total * percent / 100)` (exact arithmetic). Count and percent
  entries may mix.
- A line may carry several filters and counts toward each one's quota;
  quotas may sum over 100% (overlap) and no balance remainder step is applied
  to filters. Unfiltered lines count toward no filter.
- A filter absent from the plan has quota 0 and must not appear. The filter
  plan is mechanically checked: a known filter on a line but absent from the
  plan is `filter_unplanned`; actual lines carrying a planned filter must
  equal its planned lines or `filter_count` reports the filter, actual and
  planned counts.
- `(notranslate)` is allowed and counted but is non-gating in the silence
  report.

In the `edcpe.py rules targets` per-tag table the source suffix is
`(override: <pattern>)` when a user override matched, `(default, cap 2)` when
the tag's target comes from `target_total` lowered by the default cap (for
example `edcpe: DefaultCommanderAddress: 2 (default, cap 2)`), and `(default)`
otherwise.

`edcpe.py rules targets` prints the per-tag target table and summary, the
theme balance (per-theme quota and amount, then the themed total) and the
filter balance (each planned filter, its quota and planned lines, then the
filtered-lines total), or exits 1 with aggregated `error:`/`fix:` findings.
It also prints advisory `warning:` lines on stderr for high repetition risk
(targets > 8 with no filter register carrying lines or fewer than 4 variation
sources) and still exits 0; warnings are not errors.

## Filter report model and output

`edcpe.py filter-report [--tag <tag>]` parses the selected profile's family
file (the same reader as `content`; missing/unparseable/attribution findings
refuse with exit 1) and prints:

- the header, total lines and tag count, and actual vs planned per-filter
  usage;
- an **isolated-dimension eligibility simulation** for every Ship AI
  Personality setting dimension. For each dimension, a line is eligible if it
  does not carry a filter of that dimension, or carries one that matches the
  state under test; all other filter dimensions are treated as favourable
  (satisfied) so each setting is measured independently. **The All Business
  dimension is the exception:** its two states use the wiki semantics —
  `All Business ON` counts only lines carrying `(allbusiness)` (unflagged
  lines are not selectable), and `All Business OFF` counts only lines not
  carrying `(allbusiness)`; other dimensions are still treated as favourable.
  `(notranslate)` belongs to no dimension and is ignored.
- **warnings** as `warning:` lines for every state where the eligible total
  is 0, the eligible share is <5% of the total (`eligible * 20 < total`), or
  any tag with content has 0 eligible lines (the silenced tags are listed).
  Warnings never fail (exit 0); invalid rules, or a missing/unparseable family
  file, refuses with exit 1.
- `--tag <tag>` (leading `@` optional) prints the per-tag eligibility matrix
  for that tag across all setting states.

The 30 setting rows, in order:

- `All Business ON`
- `All Business OFF`
- `Profanity ON`
- `Profanity OFF`
- `Dislikes Mining ON`
- `Dislikes Mining OFF`
- `Sweetheart Mode ON`
- `Sweetheart Mode OFF`
- `Innuendo ON`
- `Innuendo OFF`
- `Alcohol Free OFF`
- `Alcohol Free ON`
- `Vegan OFF`
- `Vegan ON`
- `Tough Love ON`
- `Tough Love OFF`
- `Crime attitude Neutral`
- `Crime attitude Dislikes`
- `Crime attitude Likes`
- `Commander gender Male`
- `Commander gender Female`
- `Commander gender Non-specific`
- `AI gender Male`
- `AI gender Female`
- `AI gender Non-specific`
- `Xeno stance Anti`
- `Xeno stance Peace`
- `Xeno stance Pro`
- `Home system In home system`
- `Home system Not in home system`

Output lines (stdout, exit 0):

- `edcpe: filter report: profile <slug> - <label>` (with ` (tag @<tag>)`
  appended for `--tag`)
- `edcpe: lines: <total> across <tag> tag(s)`
- `edcpe: filter (<name>): <actual> line(s), planned <planned>`
- `edcpe: filter (<name>): <used> line(s), unplanned`
- `edcpe: setting <label>: <eligible>/<total> line(s) (<percent>%) - ok`
- `edcpe: setting <label>: <eligible>/<total> line(s) (<percent>%) - WARNING`
- `edcpe: warning: setting <label> leaves <eligible>/<total> line(s) (<percent>%)`
  (with ` and silences <n> tag(s): @tag, ...` when tags are silenced)
- `edcpe: no silence warnings: every setting state leaves at least 5% of lines eligible and at least one line in every tag with content`

The filter report is a human gate, not a validator failure: the Process
relays every `warning:` line and lets the human decide.

## Commands and exit codes

Uniform exit codes: **0 success, 1 refused/findings, 2 usage error** (a usage
error's message goes to stderr, so stdout stays parseable). Run commands from
the content root as `python <skill-dir>/scripts/edcpe.py <command>`.

| Command | What it does | Exit codes |
|---|---|---|
| `edcpe.py doctor` | environment and path checks: `python` (3.14+), `content root` writable, `edcopilot root`, `custom files folder`, `runtime repo` (OK git + auto-commit on/off, or WARN non-git backups), `speech extensions master` (WARN missing), `profiles` (FAIL corrupt active pointer, OK count/active or WARN none), `rules` (WARN none/invalid? FAIL corrupt with a `fix:` hint), `generated` (WARN missing), `speech extensions live` (WARN missing). `OK`/`FAIL` lines carry indented `fix:` hints under `FAIL`; bare `WARN` lines never move the exit code | 0 all pass, 1 any `FAIL` |
| `edcpe.py profile list` | list profiles with the active marker (`*`) and label as `* <slug> - <label>` / `  <slug> - <label>`; prints `edcpe: no profiles` when none exist | 0 normally, 1 if the active pointer is corrupt |
| `edcpe.py profile new <slug> [--label <text>]` | create `profiles/<slug>.json` from the default rules; refuses an existing profile or invalid slug; sets the active pointer when none exists; prints `edcpe: created profile: <slug>` | 0, 1 refusal, 2 usage |
| `edcpe.py profile use <slug>` | set the active profile pointer atomically; refuses an invalid or missing profile; prints `edcpe: active profile: <slug>` | 0, 1 refusal, 2 usage |
| `edcpe.py rules show` | print the selected profile's rules JSON in schema order (indent 2), defaults when missing | 0, 1 missing/corrupt profile |
| `edcpe.py rules set <key> <value>` | set one scalar key: `label`, `target_total`, `replace_shipped`, `canon_as_reality` or `language`; other keys are usage errors; saves atomically; prints `edcpe: <key> = <json value>` | 0 success, 1 range/blank refusal, 2 type/unknown-key usage |
| `edcpe.py rules list-set <key> [<item> ...]` | replace `personality`, `tone`, `banned_words` or `lore_sources`; no items clears the list; blank items are refused; prints `edcpe: <key> = <json list>` | 0 success, 1 refusal, 2 unknown-key usage |
| `edcpe.py rules target-add <pattern> <count>` | append a target override (count is a non-negative integer); a leading `@` is stripped from the pattern; prints `edcpe: target override: <pattern> = <count>` | 0 success, 1 blank pattern or negative count, 2 non-integer usage |
| `edcpe.py rules target-remove <pattern>` | remove the first target override matching the pattern exactly; prints `edcpe: removed target override: <pattern>` | 0 success, 1 unknown pattern |
| `edcpe.py rules targets` | prints the resolved per-tag target table (`edcpe: <tag>: <target> (override: <pattern>)`, `(default, cap 2)` or `(default)`, then `edcpe: <N> tag(s), <M> phrase(s)`), the theme balance (`edcpe: theme <name>: <quota> phrase(s) (count N)` or `(percent P)`, then `edcpe: themed phrases: <sum>/<phrase_total>`) and the filter balance (`edcpe: filter <name>: <planned> line(s) (count N)` or `(percent P)`, then `edcpe: filtered lines (filters may overlap): <sum>/<phrase_total>`), or exits 1 with aggregated `error:`/`fix:` findings. It also prints advisory `warning:` lines on stderr for high repetition risk (targets > 8 with no filter register carrying lines or fewer than 4 variation sources) and still exits 0 — warnings are not errors | 0 clean balanced plan (even with warnings), 1 incomplete/invalid |
| `edcpe.py rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | add a theme (count or percent required); prints `edcpe: added theme: <name>` | 0 success, 1 duplicate/blank/range, 2 usage |
| `edcpe.py rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>]` | edit a theme in place (at least one option required; `--count` clears percent, `--percent` clears count); prints `edcpe: updated theme: <name>` | 0 success, 1 unknown/blank/range, 2 usage |
| `edcpe.py rules theme-remove <name>` | remove a theme by case-insensitive name; prints `edcpe: removed theme: <name>` | 0 success, 1 unknown |
| `edcpe.py rules filter-add <name> (--count <n> \| --percent <p>)` | add a filter quota (name matched case-insensitively to the 21, stored canonical); prints `edcpe: added filter: <name> = <amount>` | 0 success, 1 duplicate/unknown/range, 2 usage |
| `edcpe.py rules filter-edit <name> (--count <n> \| --percent <p>)` | edit a filter quota in place (`--count` clears percent, `--percent` clears count); prints `edcpe: updated filter: <name>` | 0 success, 1 unknown/range, 2 usage |
| `edcpe.py rules filter-remove <name>` | remove a filter quota by case-insensitive name; prints `edcpe: removed filter: <name>` | 0 success, 1 unknown |
| `edcpe.py status` | prints six prose lines: `content root`, `edcopilot root`, `profiles`, `rules`, `generated`, `live` (see Status and doctor) | always exits 0 |
| `edcpe.py content` | one JSON document: `present`, `profile`, `family_path`, `blocks` (`tag`, `lines` with `REPLACE` excluded, `provenance`) and per-tag `tags` phrase counts; missing = `present: false`; on a fresh content root with no explicit `--profile`, no `EDCPE_PROFILE`, no active pointer and no profiles prints `present: false`, `profile: null`, `family_path: null`, empty `blocks`/`tags` (exit 0); an explicit missing `--profile`, corrupt active pointer or multiple profiles without an active pointer still refuses; attribution/parse findings refuse on stderr, exit 1, no JSON | 0, 1 corrupt/unparseable, 2 usage |
| `edcpe.py validate [--live]` | validates the generated family file (default) or the live attributed blocks (`--live`); findings print as `error:`/`warning:` lines on stderr; exit 1 on any error; silent on success (exit 0, no findings); `--live` ignores other tags and lines, reports owned-tag foreign live blocks as `tag_conflict`, and does not require owned tags absent from live | 0 clean (warnings do not fail), 1 error findings, 2 usage |
| `edcpe.py filter-report [--tag <tag>]` | isolated-dimension setting simulation over the selected profile's family file, per-filter usage, warnings, optional per-tag matrix; warnings exit 0, invalid/missing refuses exit 1 | 0, 1, 2 |
| `edcpe.py write --payload <file\|->` | validates the complete tag-block payload against the rules, renders the attribution pair + `@Tag` + optional `REPLACE` + lines, validates the rendered content, writes the family file atomically and refreshes `generated/README.md`; invalid payloads write nothing; validation warnings print as `warning:` lines on stderr without changing the exit code or stdout; prints `edcpe: wrote <N> tag block(s), <M> phrase(s); file: <path>` | 0 success, 1 refusal, 2 usage |
| `edcpe.py push [--co-author <value>]` | re-validates the family file (any error finding or invalid/missing rules refuses before write, backup or commit; warning-level findings print as `warning:` lines on stderr before pushing without changing the exit code or stdout), then surgically reconciles the owned tag blocks into the live `EDCoPilot.SpeechExtensions.Custom.txt` | 0 success, 1 refusal, 2 usage |
| `edcpe.py version` | prints `4.0.1` (the `version` subcommand) | 0 |

## Write payload

The payload is the **complete content set** for the profile's family file
(top-up is assembled by the agent from `edcpe.py content` output plus new
lines):

```json
{
  "blocks": [
    {
      "tag": "FSSEarthlikeWorldDiscovered",
      "lines": [
        "<Commander>, that is an Earth-like world. <$bodyShort>, our <$nth> today.",
        "(profanity)Another Earth-like. Not bad, <Commander>."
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

- Each block: non-empty `tag` naming an owned tag, a non-empty `lines` list of
  non-empty strings (blank-after-strip lines, embedded CR/LF, lines starting
  with `<!--` and lines starting with `@` are rejected), and an optional
  per-block `provenance`; top-level `provenance` is the fallback for blocks
  lacking their own.
- Every block needs effective provenance with non-empty `model` and
  `thinking_level`; `prompted_by` falls back to the content config's
  `[commander].name`, then `unknown`. Values are normalised: each CR and LF
  becomes a space, the value is stripped, and a blank value reads `unknown`.
- The writer rejects duplicate tag blocks, unknown tags, and blocks whose tag
  has effective target 0. A block missing for a positive target and a count
  mismatch are `count_tag` findings via the content validation; an owned tag
  with no configured target is a `rules` finding. Unknown payload keys are
  ignored (forward compatible). Errors are aggregated as `error:`/`fix:` pairs.
- `lines` are phrase lines only; the writer inserts `REPLACE` as the first
  content line of every block when `rules.replace_shipped` is true. `write`
  renders the attribution pair + `@Tag` + (optional `REPLACE`) + lines per
  block in the payload's tag order, validates the rendered text with the same
  validator as `validate`, writes the family file atomically (UTF-8 without
  BOM, preserving the existing family file's dominant newline; a new file
  uses `os.linesep`), and refreshes `generated/README.md` byte-identically.
  There is no manifest for this family.

`edcpe.py content` is the read side: one JSON document with `present`,
`profile`, `family_path`, `blocks` (each `tag`, phrase `lines` with `REPLACE`
excluded, and `provenance` from the attribution pair) and per-tag `tags`
phrase counts. A missing family is `present: false` with exit 0. On a fresh
content root with no profiles (no explicit `--profile`, no `EDCPE_PROFILE`, no
readable active pointer and `list_profiles` empty) `content` is a valid empty
state: it prints `{"present": false, "profile": null, "family_path": null,
"blocks": [], "tags": {}}` (indent 2) and exits 0. An explicit missing
`--profile`, a corrupt active pointer, or multiple profiles with no active
pointer still refuses with exit 1; an attribution or parse finding refuses on
stderr with exit 1 and no JSON.

## Write, push, surgical merge and runtime deploy

`edcpe.py push --co-author "<value>"` re-validates the family file first; any
error-level finding (or invalid/missing rules) refuses before any write,
backup or commit. The live target is `<EDCoPilot root>/User custom
files/EDCoPilot.SpeechExtensions.Custom.txt`; its folder is the runtime
repository when a `.git` entry sits directly in it (no parent-directory
search).

**Surgical reconciliation** of the owned tags (scoped by this skill's
attribution):

- Family block for an owned tag whose live tag block is absent → append the
  block (attribution pair, tag line, optional `REPLACE`, lines) at EOF.
- Family block for an owned tag whose live tag block carries this skill's
  attribution pair → replace the live region (the two attribution comment
  lines directly above the tag line, the tag line and its content lines up to
  the first blank line, next `@` line, comment line, or EOF) in place with the
  family rendering.
- An owned tag with an existing live block **without** this skill's
  attribution → refuse (`error:`/`fix:` naming the tag and the line), leaving
  live untouched; the user resolves the conflict.
- A duplicate live block attributed to this skill for the same owned tag →
  refuse (`error:`/`fix:` naming the tag, the duplicate line and the first
  line), leaving live untouched; the user removes one duplicate block by hand.
- An owned tag with a block attributed to this skill in live but absent from
  the selected profile's family file (target 0) → remove that block's owned
  region and collapse the blank separation at the removal site. This is how a
  **profile swap** removes blocks the previous personality had and the new one
  does not.

Every other line — station-events blocks, system-content blocks, canned-
phrase blocks, fleet-carrier blocks, user header, user-defined tokens,
foreign comments outside the owned attribution pair, loose content lines after
a blank line, and blank lines outside the owned region — is preserved
verbatim. Output is UTF-8 without BOM in the live file's dominant newline
(`os.linesep` when the live file is missing); writes are atomic (temp sibling
+ `os.replace`).

If the reconciled result equals the current live bytes → no-op: no write, no
backup, no commit, exit 0, and the CLI prints
`edcpe: live copilot blocks already up to date (<N> block(s)); no backup or commit`.

**Profile swap:** profile A pushed, then profile B written and pushed: B's
blocks replace A's attributed blocks for every owned tag they share; A's
attributed blocks for owned tags absent from B are removed; the live file ends
holding only B's copilot-event blocks (plus other skills' and user lines). The
attribution stays `using edcopilot-copilot-events@<version>`; the profile is
identified by the family file path (`Copilot-Events-<slug>.txt`) and the active
pointer, not by the attribution. `status` compares live attributed blocks with
the selected profile's family rendering.

**Runtime repository** (live folder is git-backed), same contract as the
sibling pushes:

- A dirty runtime tree refuses before writing (`git status --porcelain
  --untracked-files=all` non-empty: commit, stash or remove those changes
  first; push stages only the live file and never sweeps unrelated changes).
- With auto-commit on, `--co-author` is required and must be a single line
  with no CR/LF; its value is the trailer text after `Co-authored-by: `, e.g.
  `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. `--co-author` is only used
  for a git-backed runtime commit: on a non-git runtime folder it is not
  needed and is ignored (timestamped backup instead).
- The live file is written atomically and committed alone with subject
  `feat: deploy copilot events custom file`, a blank line, then
  `Co-authored-by: <value>`. No timestamped backup is made there: git history
  is the rollback.
- A failed stage or commit restores the previous live bytes (or removes a
  newly created live file), unstages the live path best-effort, and refuses.
- With `EDCPE_AUTO_COMMIT` set to `false`/`0`/`no`/`off` (case-insensitive),
  push writes the live file without committing, leaving the runtime
  repository dirty for the agent to commit and push manually.

**Non-git runtime folder:** if the existing live file is non-empty, push backs
up its exact bytes (BOM and newlines included) to
`<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`
(UTC, same-second collisions take `-1`, `-2`, ...), then writes atomically; a
missing or 0-byte live file is not backed up. On a non-git runtime folder
`--co-author` is not needed and is ignored (the timestamped backup is used
instead of a runtime commit).

**Push output lines:**

- `edcpe: pushed <N> tag block(s); runtime commit: <short-sha>`
- `edcpe: pushed <N> tag block(s); auto-commit disabled: commit the live file in the runtime repository`
- `edcpe: pushed <N> tag block(s); backup: <path>`
- `edcpe: pushed <N> tag block(s); no previous live content to back up`
- `edcpe: live copilot blocks already up to date (<N> block(s)); no backup or commit`

### Top-up preconditions and provenance ruling

**Top-up preconditions (never trim).** Read `edcpe.py content` first; every
existing block's tag must have an effective target at least its existing line
count, and tags with target 0 must have no existing block. If existing content
exceeds a target or a target became 0 (or a tag was removed from the rules),
do not delete lines: stop and ask the human to choose either a full rewrite or
adjusted rules targets, then continue. Never trim.

**Sameness-gate trimming exception.** Lowering a tag's target after an
explicit human choice at the sameness gate allows removing that tag's excess
lines — the only human-approved trimming exception to the never-trim rule.
The commander chooses to lower the affected tags' targets (apply with
`edcpe.py rules target-add <pattern> <count>`), add variation levers, or accept
as-is; the excess lines are removed only after that explicit choice.
Otherwise never trim.

**Top-up provenance ruling.** A block carried over unchanged keeps its parsed
provenance from `edcpe.py content` in the new payload; a block whose content
changed (lines added, removed or edited) takes the current payload's
provenance, because the attribution pair is a retrospective record of the
model that last wrote that block. The top-level payload `provenance` is never
used to stamp carried-over blocks the agent did not author. A block whose
attribution pair is missing or unparseable is a parser finding
(`attribution_missing` or `attribution_invalid`): `content` refuses — it
prints the findings on stderr and exits 1 with no JSON. Repair the attribution
pair (the exact two-line form naming this skill) or do a full rewrite.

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
be closed before `edcpe.py push` writes the live file; closing it is the
user's action. Ask the user to close EDCoPilot before running `edcpe.py push`,
and ask them to restart EDCoPilot afterwards so the new copilot events load.

After the push, commit the content repository and push both repositories'
commits to their remotes: the content repository's commit and, when the
runtime folder is git-backed, the runtime repository's commit (if
`EDCPE_AUTO_COMMIT` was off, commit and push the runtime live file manually).

Then ask the user to run the in-game test: test copilot events in game (the
in-game test gate) and confirm the lines are heard and fit before calling the
run complete. If something is wrong, `edcpe.py validate --live` checks the
deployed file. Roll back through the runtime repository's git history when
the runtime folder is git-backed (push made no backup there); in a non-git
folder, the backup under `<state_dir>/backups/` holds the previous non-empty
bytes for a rollback.

## Git flow

There are two repositories:

- the **content repository** (the content root): this profile's rules file
  under `context/copilot-events/*`, the generated family file
  `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`, and
  the refreshed `generated/README.md`;
- the **runtime deployed-output repository**: `<EDCoPilot root>/User custom
  files`, when that folder itself is a git repository tracking the live custom
  files (detected by a `.git` entry directly in the folder; no parent-directory
  search).

**Content repository.** This commit/push step applies when the content root
is a git repository; if the content root has no `.git`, skip the content
commit and push (the generated artifacts are still written) and note it in
the handoff. After a write or push that changed them, the agent commits the
profile rules JSON, the generated family file
`generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt` and
the refreshed `generated/README.md`, using a conventional subject such as
`feat: copilot events — <summary>` or `fix: copilot events — <summary>`, and
ends the commit message with the single attribution trailer in the final
paragraph separated by one blank line:
`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. Never commit
the live SpeechExtensions custom file or the backups under
`<state_dir>/backups/` to the content repository. Push the content
repository's commits to its remote.

**Runtime deployed-output repository.** When the live folder is git-backed,
`edcpe.py push --co-author "<value>"` commits the changed live file there with
subject `feat: deploy copilot events custom file`, a blank line, then
`Co-authored-by: <value>`. No timestamped backup is made there: git history
is the rollback. The runtime tree must be clean before push, the backups
directory is never staged or committed, and with `EDCPE_AUTO_COMMIT=false` the
agent commits and pushes the live file manually. After the push, push the
runtime repository's commit to its remote.

## Status and doctor

- `edcpe.py status` always exits 0 and prints six prose lines: `content
  root`, `edcopilot root`, `profiles` (`<N> profile(s), active: <slug>` or
  `none`, or `invalid` with the corrupt-pointer message), `rules` (`not
  configured` with the rules path, `invalid` with the first problem, or
  `configured` with tag(s)/override(s)/theme(s)/filter(s) counts and
  `replace`/`supplement`), `generated` (`missing`, `invalid` with the first
  problem, or `<N> tag(s), <M> phrase(s)`), and `live` (`missing`, `in sync
  with generated (<N> block(s))`, or `differs from generated`, comparing this
  skill's attributed blocks in live with the family rendering). Corrupt rules,
  invalid generated files and unreadable or conflicting live content are
  reported in their line, never an exception.
- `edcpe.py doctor` prints one line per check: `OK  label: detail` or `FAIL
  label: detail` with an indented `fix:` hint under failures, plus bare `WARN`
  lines for optional files. Checks: `python` (3.14+), `content root`
  (writable), `edcopilot root`, `custom files folder`, `runtime repo` (OK git
  + auto-commit on/off, or WARN non-git backups under `<state_dir>/backups`),
  `speech extensions master` (WARN missing), `profiles` (FAIL corrupt active
  pointer, OK count/active or WARN none), `rules` (WARN none or unconfigured,
  FAIL corrupt with a `fix:` hint), `generated` (WARN missing),
  `speech extensions live` (WARN missing).
  Any FAIL exits 1; bare WARN lines never move the exit code.
