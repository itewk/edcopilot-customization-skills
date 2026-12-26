# generated/ — deployed artifacts

This folder holds the deployable artifacts the EDCoPilot customization
skills assemble. It is written by the skills, not by hand: all three skills
ship the same template for this file and rewrite it byte-identically on
every family write, so the last writer wins harmlessly. Do not hand-edit
it; edit the skill's template instead.

## context/ vs generated/

The content repository splits into two top-level folders:

- `context/` — the authored sources: system dossiers and per-system rules
  (`context/systems/`), the canned-phrases rules document
  (`context/npc-phrases/`), and the space-chatter rules, manifest and notes
  (`context/space-chatter/`). These are the work products the skills read
  and refine.
- `generated/` — the deployed artifacts the skills assemble from those
  sources. The folder name under `generated/` *is* the destination
  file's basename, so the family-to-destination mapping stays structural
  rather than a naming convention.

## family -> destination map

| family file | destination |
| --- | --- |
| `EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt` (edcph, canned phrases) | `EDCoPilot.SpeechExtensions.Custom.txt` |
| `EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt` (edcg, system content) | `EDCoPilot.SpeechExtensions.Custom.txt` |
| `EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` (edcsc, space chatter) | `EDCoPilot.SpaceChatter.Custom.txt` |

The two speech-extension family files feed the same live file,
`EDCoPilot.SpeechExtensions.Custom.txt`. Each family file holds
self-contained managed blocks: attribution comments, the `@tag` header and
the lines. The live file's own header and any user-defined tokens live
only there, never in a family file. The space-chatter family file feeds its
own live file, `EDCoPilot.SpaceChatter.Custom.txt`, which the space-chatter
skill owns whole. The space-chatter family file holds `[example]`
conversation blocks only — no comment lines and no `REPLACE` line — so it is
comment-free and copy-pasteable. Its per-block provenance (`prompted_by`,
`model`, `thinking_level`) is recorded in the `context/space-chatter/`
manifest, not in the file.

## deploying

Preferred: run the owning skill's push command, which deploys the family
file into the live custom file in EDCoPilot's "User custom files" folder:

- `edcph.py push` — deploys the whole `NPC-Phrases.txt` family, surgically
  replacing the target region in the live file and preserving every other
  line.
- `edcg.py push --system "<name>"` — deploys that system's blocks from
  `System-Colonization.txt`, surgically replacing only that region.
- `edcsc.py push` — validates the comment-free `Station-Chatter.txt` family
  and copies it over the whole `EDCoPilot.SpaceChatter.Custom.txt` live
  custom file verbatim. When the live custom file's folder is a git
  repository it commits the changed live file there (no timestamped backup;
  git history is the rollback); otherwise it backs up the previous non-empty
  live content under `<state_dir>/backups/`.

Manual copy also works: append the speech-extension family file's managed
blocks to the live `EDCoPilot.SpeechExtensions.Custom.txt`, or copy the
space-chatter family file `Station-Chatter.txt` over the live
`EDCoPilot.SpaceChatter.Custom.txt`, in EDCoPilot's "User custom files"
folder. The speech-extension family files hold self-contained managed blocks
(attribution comments + tag + lines), so appending them is what push does
surgically. The space-chatter family file is comment-free with no `REPLACE`
line, so a manual copy works for it too. After a manual copy, commit the
live `EDCoPilot.SpaceChatter.Custom.txt` in the runtime repository when that
folder is git-backed. Close EDCoPilot before either method, and
restart it after.

## what push does not touch

EDCoPilot's header comments and user-defined tokens (e.g. `@RandomShipName`)
live only in the live speech-extensions file, never in any family file.
Push preserves them there; they are not part of the family-to-destination
mapping above.

The space-chatter live file is owned by its skill and replaced whole on
push, so there are no user-defined regions to preserve in it: hand edits
belong in the content repository, not in the live file.
