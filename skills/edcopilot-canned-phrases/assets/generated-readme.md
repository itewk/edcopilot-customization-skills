# generated/ — deployed speech-extension artifacts

This folder holds the deployable artifacts the EDCoPilot customization
skills assemble. It is written by the skills, not by hand: both skills
ship the same template for this file and rewrite it byte-identically on
every family write, so the last writer wins harmlessly. Do not hand-edit
it; edit the skill's template instead.

## context/ vs generated/

The content repository splits into two top-level folders:

- `context/` — the authored sources: system dossiers and per-system rules
  (`context/systems/`), and the canned-phrases rules document
  (`context/npc-phrases/`). These are the work products the skills read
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

Both family files feed the same live file,
`EDCoPilot.SpeechExtensions.Custom.txt`. Each family file holds
self-contained managed blocks: attribution comments, the `@tag` header and
the lines. The live file's own header and any user-defined tokens live
only there, never in a family file.

## deploying

Preferred: run the owning skill's push command, which surgically replaces
the target region in the live file and preserves every other line:

- `edcph.py push` — deploys the whole `NPC-Phrases.txt` family.
- `edcg.py push --system "<name>"` — deploys that system's blocks from
  `System-Colonization.txt`.

Manual copy also works: append the family file's managed blocks to the
live `EDCoPilot.SpeechExtensions.Custom.txt` in EDCoPilot's "User custom
files" folder. The family files hold self-contained managed blocks
(attribution comments + tag + lines), so appending them is what push does
surgically. Close EDCoPilot before either method, and restart it after.

## what push does not touch

EDCoPilot's header comments and user-defined tokens (e.g. `@RandomShipName`)
live only in the live file, never in any family file. Push preserves them
there; they are not part of the family-to-destination mapping above.