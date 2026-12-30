# generated/ — deployed artifacts

This folder holds the deployable artifacts the EDCoPilot customization
skills assemble. It is written by the skills, not by hand: all five skills
ship the same template for this file and rewrite it byte-identically on
every family write, so the last writer wins harmlessly. Do not hand-edit
it; edit the skill's template instead.

## context/ vs generated/

The content repository splits into two top-level folders:

- `context/` — the authored sources: system dossiers and per-system rules
  (`context/systems/`), the canned-phrases rules document
  (`context/npc-phrases/`), the space-chatter rules, manifest and notes
  (`context/space-chatter/`), the station-events rules
  (`context/station-events/`), the fleet-carrier-events rules
  (`context/fleet-carrier-events/`), and the copilot-events personality
  profiles and active-profile pointer (`context/copilot-events/`, one rules
  file per profile under `context/copilot-events/profiles/`). These are the
  work products the skills read and refine.
- `generated/` — the deployed artifacts the skills assemble from those
  sources. The folder name under `generated/` *is* the destination
  file's basename, so the family-to-destination mapping stays structural
  rather than a naming convention.

## family -> destination map

| family file | destination |
| --- | --- |
| `EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt` (edcph, canned phrases) | `EDCoPilot.SpeechExtensions.Custom.txt` |
| `EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt` (edcg, system content) | `EDCoPilot.SpeechExtensions.Custom.txt` |
| `EdCoPilot.SpeechExtensions.Custom/Station-Events.txt` (edcsc, station events) | `EDCoPilot.SpeechExtensions.Custom.txt` |
| `EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt` (edcfc, fleet carrier events) | `EDCoPilot.SpeechExtensions.Custom.txt` |
| `EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<profile>.txt` (edcpe, copilot events, one file per personality profile) | `EDCoPilot.SpeechExtensions.Custom.txt` |
| `EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` (edcsc, space chatter) | `EDCoPilot.SpaceChatter.Custom.txt` |

The five speech-extension family files feed the same live file,
`EDCoPilot.SpeechExtensions.Custom.txt`. Each speech-extension family file
holds self-contained managed blocks: attribution comments, the `@tag` header
and the lines. The live file's own header and any user-defined tokens live
only there, never in a family file. The station-events family file
(`Station-Events.txt`) holds managed blocks for the 34 station-event tags,
each with its attribution comments, `@Tag`, optional `REPLACE` line (when
the events rules enable the global `replace_shipped` option) and phrase
lines. The fleet-carrier-events family file (`Fleet-Carrier-Events.txt`)
holds managed blocks for the 43 fleet-carrier tags, each with its
attribution comments, `@Tag`, optional `REPLACE` line (when the
fleet-carrier-events rules enable the global `replace_shipped` option) and
voice-led phrase lines. The copilot-events family is one file per personality
profile (`Copilot-Events-<profile>.txt`, the profile's slug in the family
name); each profile's family file holds managed blocks for the owned
copilot-event tags, each with its attribution comments, `@Tag`, optional
`REPLACE` line (when the profile's rules enable the global `replace_shipped`
option) and phrase lines. The space-chatter family file feeds its own live
file, `EDCoPilot.SpaceChatter.Custom.txt`, which the space-chatter skill owns
whole. The space-chatter family file holds `[example]` conversation blocks
only — no comment lines and no `REPLACE` line — so it is comment-free and
copy-pasteable. Its per-block provenance (`prompted_by`, `model`,
`thinking_level`) is recorded in the `context/space-chatter/` manifest, not
in the file.

## deploying

Preferred: run the owning skill's push command, which deploys the family
file into the live custom file in EDCoPilot's "User custom files" folder:

- `edcph.py push` — deploys the whole `NPC-Phrases.txt` family, surgically
  replacing the target region in the live file and preserving every other
  line.
- `edcg.py push --system "<name>"` — deploys that system's blocks from
  `System-Colonization.txt`, surgically replacing only that region.
- `edcsc.py events push` — validates the `Station-Events.txt` family and
  surgically reconciles this skill's owned tag blocks into the shared live
  `EDCoPilot.SpeechExtensions.Custom.txt` (appending missing blocks,
  replacing its attributed blocks in place, removing owned target-0 blocks,
  preserving every other line such as edcg/edcph blocks and user tokens).
  An owned-tag live block without this skill's attribution refuses as a
  conflict. When the live custom file's folder is a git repository it
  commits the changed live file there (no timestamped backup; git history is
  the rollback); otherwise it backs up the previous non-empty live content
  under `<state_dir>/backups/`.
- `edcfc.py push` — validates the `Fleet-Carrier-Events.txt` family and
  surgically reconciles its attributed blocks into the shared live
  `EDCoPilot.SpeechExtensions.Custom.txt`, with the same append, replace,
  remove and preserve semantics as the other speech-extension families. An
  owned-tag live block without this skill's attribution refuses as a
  conflict. When the live custom file's folder is a git repository it
  commits the changed live file there (no timestamped backup; git history is
  the rollback); otherwise it backs up the previous non-empty live content
  under `<state_dir>/backups/`.
- `edcpe.py push --co-author "<value>"` — validates the selected profile's
  `Copilot-Events-<profile>.txt` family and surgically reconciles this
  skill's attributed blocks into the shared live
  `EDCoPilot.SpeechExtensions.Custom.txt` (appending missing owned-tag
  blocks, replacing this skill's attributed blocks in place, removing owned
  target-0 blocks, preserving every other line such as edcg/edcph/edcsc/edcfc
  blocks and user tokens). An owned-tag live block without this skill's
  attribution refuses as a conflict. A profile swap replaces the previous
  profile's attributed blocks for shared tags and removes the previous
  profile's blocks for tags absent from the new profile, so the live file
  ends holding only the active profile's copilot-event blocks plus other
  skills' and user lines. When the live custom file's folder is a git
  repository it commits the changed live file there with the `--co-author`
  trailer (no timestamped backup; git history is the rollback); otherwise it
  backs up the previous non-empty live content under `<state_dir>/backups/`.
- `edcsc.py push` — validates the comment-free `Station-Chatter.txt` family
  and copies it over the whole `EDCoPilot.SpaceChatter.Custom.txt` live
  custom file verbatim. When the live custom file's folder is a git
  repository it commits the changed live file there (no timestamped backup;
  git history is the rollback); otherwise it backs up the previous non-empty
  live content under `<state_dir>/backups/`.

Manual copy also works: append the system-colonization, canned-phrase,
fleet-carrier-events and copilot-events speech-extension family files'
managed blocks to the live `EDCoPilot.SpeechExtensions.Custom.txt`, or copy
the space-chatter family file `Station-Chatter.txt` over the live
`EDCoPilot.SpaceChatter.Custom.txt`, in EDCoPilot's "User custom files"
folder. The speech-extension family files hold self-contained managed blocks
(attribution comments + tag + lines); for `Station-Events.txt`,
`Fleet-Carrier-Events.txt` and `Copilot-Events-<profile>.txt`, a manual copy
must keep each owned block's attribution comments unchanged and replace
existing owned blocks in place rather than append them, because appending
blocks that already exist would duplicate the tags. Each personality profile
is a separate `Copilot-Events-<profile>.txt` family file; swapping copilot
personalities by hand means replacing the old profile's attributed
copilot-event blocks and removing the old profile's blocks for tags the new
profile no longer covers. The space-chatter family file is comment-free with
no `REPLACE` line, so a manual copy works for it too. After a manual copy,
commit the live custom file in the runtime repository when that folder is
git-backed. Close EDCoPilot before either method, and restart it after.

## what push does not touch

EDCoPilot's header comments and user-defined tokens (e.g. `@RandomShipName`)
live only in the live speech-extensions file, never in any family file.
Push preserves them there; they are not part of the family-to-destination
mapping above. Push also preserves the other skills' attributed blocks and
user lines in the shared speech-extensions live file.

The space-chatter live file is owned by its skill and replaced whole on
push, so there are no user-defined regions to preserve in it: hand edits
belong in the content repository, not in the live file.
