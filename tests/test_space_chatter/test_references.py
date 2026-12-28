"""Content tests for the space-chatter skill's six references.

Each reference has one subject and carries the contract phrases the workflow
relies on: the file format and canon meta-terms, the environment/path/command
reference and git flow, the four-phase interview, the "make sense" writing
brief, the independent review loop, and the lore sources. Every relative
markdown link must resolve and every reference must link to at least one other
reference.
"""

import re
from pathlib import Path

import pytest

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-space-station-chatter"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"

INTERVIEW = "interview.md"
WRITING_BRIEF = "writing-brief.md"
REVIEW = "review.md"
WORKFLOW = "workflow.md"
FORMAT = "format.md"
LORE = "lore-sources.md"

EVENTS_INTERVIEW = "events-interview.md"
EVENTS_WRITING_BRIEF = "events-writing-brief.md"
EVENTS_WORKFLOW = "events-workflow.md"
EVENTS_FORMAT = "events-format.md"

SPACE_CHATTER_REFERENCES = (
    FORMAT,
    INTERVIEW,
    LORE,
    REVIEW,
    WORKFLOW,
    WRITING_BRIEF,
)
EVENTS_REFERENCES = (
    EVENTS_FORMAT,
    EVENTS_INTERVIEW,
    EVENTS_WORKFLOW,
    EVENTS_WRITING_BRIEF,
)
ALL_REFERENCES = SPACE_CHATTER_REFERENCES + EVENTS_REFERENCES

# The 34 owned station-events tags, pinned as an independent contract list.
EVENTS_TAGS = (
    "StationChatterDockingRequest",
    "StationChatterDockingStandby",
    "StationChatterDockingAccepted",
    "StationChatterDockingReminder",
    "StationChatterClearThePad",
    "StationChatterDockingShipConfirm",
    "StationChatterReminderResponseHold",
    "StationChatterReminderResponseGranted",
    "StationChatterPadExcuse",
    "StationChatterDockingRejectFCLockdown",
    "StationChatterMissedTheFCJump",
    "StationChatterGoingBountyHunting",
    "StationChatterGoingBountyHuntingResponse",
    "StationChatterShipDeparting",
    "StationChatterShipDeparturePostComment",
    "StationChatterControlConfirmDeparture",
    "StationChatterMisc",
    "StationDockedRepIsAllied",
    "StationDockedRepIsFriendly",
    "StationDockedRepIsNeutral",
    "StationDockedRepIsUnfriendly",
    "StationDockedRepIsHostile",
    "StationDocked_Thargoid_Probing",
    "StationDocked_UnderAttack",
    "FullDockingSequenceDialogue",
    "SocialSpaceChatterAds",
    "SocialSpaceTopicalAnnouncements",
    "SocialSpaceTopicalAnnouncementsPREVIOUS",
    "SocialSpaceGalnetChatter",
    "SocialSpaceGalnetChatterPREV",
    "SocialSpaceChatter",
    "SocialSpaceChatterPARKED",
    "ConstructionSiteGreeting",
    "ConstructionStationChatter",
)

REFERENCE_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(?:#[^)]*)?\)")


def _read(name: str) -> str:
    path = REFERENCES / name
    assert path.is_file(), f"missing reference file: {path}"
    return path.read_text(encoding="utf-8")


def _lower(name: str) -> str:
    return _read(name).lower()


def _flat(text: str) -> str:
    return " ".join(text.split())


def _phases(text: str) -> dict[str, str]:
    """Split a reference at its ``## PHASE ...`` headings."""
    parts = re.split(r"(?m)^## (PHASE [^\n]+)\n", text)
    return {
        parts[index].strip(): parts[index + 1]
        for index in range(1, len(parts), 2)
    }


def _example_blocks(heading: str) -> dict[str, list[str]]:
    """The ``@Tag -> lines`` blocks in a fenced example in the writing brief."""
    text = _read(EVENTS_WRITING_BRIEF)
    match = re.search(
        rf"(?ms)^## {re.escape(heading)}\n\n```\n(.*?)\n```",
        text,
    )
    assert match, f"events-writing-brief.md has no {heading} code block"
    blocks: dict[str, list[str]] = {}
    current: str | None = None
    for raw in match.group(1).splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("@"):
            current = line[1:].strip()
            blocks[current] = []
        else:
            assert current is not None
            blocks[current].append(line)
    return blocks


def _validate_example_blocks(blocks: dict[str, list[str]]):
    """Validate example blocks as a rendered family file with exact targets."""
    from edcsc.common.attribution import render_attribution
    from edcsc.state.events_rules import TargetOverride, default_events_rules
    from edcsc.validate.events_checks import validate_events_content

    rules = default_events_rules()
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=tag, count=len(lines))
        for tag, lines in blocks.items()
    ]
    chunks = []
    for tag, lines in blocks.items():
        chunks.append(
            "\n".join(
                [
                    *render_attribution(
                        "CMDR Example", "provider/model", "high", "2.0.0"
                    ),
                    f"@{tag}",
                    *lines,
                ]
            )
        )
    text = "\n\n".join(chunks) + "\n"
    return validate_events_content(
        text,
        rules,
        master_tokens={},
        master_voices={},
        master_present=True,
    )


class TestFormat:
    """The domain format the validator enforces."""

    def test_documents_block_delimiters_and_speakers(self):
        text = _read(FORMAT)
        assert "[example]" in text
        assert "[\\example]" in text
        assert "[<speaker>] message" in text
        for speaker in (
            "[<ship1>]",
            "[<ship2>]",
            "[<ship3>]",
            "[<ship4>]",
            "[<stationname>]",
        ):
            assert speaker in text, f"format.md never names speaker {speaker}"
        lowered = text.lower()
        assert "case-insensitive" in lowered
        assert "lowercase" in lowered

    def test_documents_wiki_tokens_and_master_file_token_names(self):
        text = _read(FORMAT)
        for token in (
            "<cmdrname>",
            "<cmdraddress>",
            "<myshipname>",
            "<fuellevels>",
            "<starsystem>",
            "<randomstarsystem>",
            "<stationname>",
            "<fcCaptain>",
        ):
            assert token in text, f"format.md misses wiki token {token}"
        for token in (
            "<callsign>",
            "<othercallsign>",
            "<flightnum>",
            "<localdestination>",
            "<mycallsign>",
            "<shipcorporation>",
        ):
            assert token in text, f"format.md misses master token {token}"
        lowered = text.lower()
        assert "wiki" in lowered
        assert "master file" in lowered
        assert "case-insensitive" in lowered

    def test_documents_conditions(self):
        text = _read(FORMAT)
        lowered = text.lower()
        for condition in ("(not-station)", "(not-planet)", "(not-deep-space)"):
            assert condition in text, f"format.md misses condition {condition}"
        assert "leading" in lowered
        assert "unknown" in lowered
        assert "not treated as a condition" in lowered or "ordinary prose" in lowered

    def test_documents_replace_forbidden_rule(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "REPLACE" in text
        assert "replace_forbidden" in text
        assert "replace_shipped" not in lowered
        assert "no replace keyword" in lowered
        assert "supplement" in lowered
        assert "first" in lowered and "[example]" in text

    def test_documents_no_comment_rule(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "comment_forbidden" in text
        assert "no comment lines" in lowered
        assert "edcopilot rejects comments" in lowered
        assert "copy-pasteable" in lowered
        assert "<!--" in text
        assert "safe in the live file" not in lowered
        assert "tolerated in the live file" not in lowered
        assert "attribution_missing" not in text
        assert "Prompted-By" not in text
        assert "Authored-By" not in text
        assert "unclosed on purpose" not in lowered

    def test_documents_manifest_provenance(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "provenance" in lowered
        for field in ("prompted_by", "model", "thinking_level"):
            assert field in text, f"format.md misses provenance field {field!r}"
        assert "manifest" in lowered
        assert "null" in text
        assert "legacy" in lowered or "older" in lowered
        assert "edcsc.py content" in lowered
        assert "from the manifest" in lowered
        assert "not part of the fingerprint" in lowered

    def test_documents_encoding_rules(self):
        text = _read(FORMAT)
        lowered = text.lower()
        assert "ASCII" in text
        assert "UTF-8" in text
        assert "BOM" in text
        assert "0x20" in text and "0x7E" in text
        assert "utf-8-sig" in lowered
        assert "no comment-line exemption" in lowered
        assert "🤖" not in text

    def test_documents_canon_meta_terms_verbatim(self):
        text = _read(FORMAT)
        for term in (
            "Elite Dangerous",
            "game",
            "gamer",
            "gaming",
            "player",
            "players",
            "simulation",
            "simulated",
            "NPC",
            "NPCs",
            "respawn",
            "gameplay",
            "developer",
            "developers",
        ):
            assert term in text, f"format.md misses canon meta-term {term!r}"
        assert "canon_as_reality" in text
        assert "word-boundary" in text or "word boundary" in text

    def test_documents_master_file_read_only_quirks(self):
        text = _read(FORMAT)
        lowered = text.lower()
        assert "read-only" in lowered
        assert "token inventory" in lowered
        assert "[\\example] (edited)" in text
        assert "[<\\example>]" in text
        assert "malformed" in lowered
        assert "never" in lowered

    def test_documents_the_validation_codes(self):
        text = _read(FORMAT)
        for code in (
            "replace_forbidden",
            "example_nested",
            "example_stray",
            "example_unclosed",
            "outside_block",
            "line_malformed",
            "speaker_unknown",
            "condition_unknown",
            "message_empty",
            "block_empty",
            "comment_forbidden",
            "master_missing",
            "token_unknown",
            "turns_min",
            "turns_max",
            "count_total",
            "banned_word",
            "canon_meta",
            "ascii",
            "duplicate",
            "manifest_missing",
            "manifest_invalid",
            "manifest_blocks",
            "manifest_fingerprint",
            "manifest_theme",
            "theme_count",
            "encoding",
        ):
            assert code in text, f"format.md misses validation code {code!r}"
        for retired in (
            "replace_in_block",
            "replace_missing",
            "replace_misplaced",
            "replace_unexpected",
            "attribution_missing",
        ):
            assert retired not in text, (
                f"format.md still lists retired validation code {retired!r}"
            )


class TestWorkflow:
    """Environment variables, paths, commands, write/push semantics and git."""

    def test_documents_the_environment_resolution_chains(self):
        text = _read(WORKFLOW)
        lowered = text.lower()
        for name in (
            "EDCSC_EDCOPILOT_ROOT",
            "EDCG_EDCOPILOT_ROOT",
            "EDCSC_CONTENT_ROOT",
            "EDCG_CONTENT_DEFINITIONS_ROOT",
            "EDCSC_STATE_DIR",
            "edcopilot-customization-generator.toml",
            "[roots]",
            "C:/EDCoPilot",
        ):
            assert name in text, f"workflow.md misses {name!r}"
        assert text.index("EDCSC_EDCOPILOT_ROOT") < text.index(
            "EDCG_EDCOPILOT_ROOT"
        )
        assert text.index("EDCG_EDCOPILOT_ROOT") < text.index("[roots]")
        assert text.index("[roots]") < text.index("C:/EDCoPilot")
        assert "working directory" in lowered or "cwd" in lowered
        assert "User custom files" in text

    def test_documents_the_content_and_state_paths(self):
        text = _read(WORKFLOW)
        for path in (
            "context/space-chatter/edcopilot-space-chatter.rules.json",
            "context/space-chatter/edcopilot-space-chatter.manifest.json",
            "generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt",
            "generated/README.md",
            "User custom files/EDCoPilot.SpaceChatter.Custom.txt",
            "working/EDCoPilot.SpaceChatter.txt",
        ):
            assert path in text, f"workflow.md misses path {path!r}"

    def test_documents_commands_and_exit_codes(self):
        text = _read(WORKFLOW)
        flat = _flat(text)
        lowered = text.lower()
        assert "0 success" in lowered
        assert "1 refused/findings" in lowered
        assert "2 usage error" in lowered
        for command in (
            "edcsc.py doctor",
            "edcsc.py status",
            "edcsc.py rules show",
            "edcsc.py rules set",
            "edcsc.py rules list-set",
            "edcsc.py rules theme-add",
            "edcsc.py rules theme-edit",
            "edcsc.py rules theme-remove",
            "edcsc.py rules targets",
            "edcsc.py validate",
            "edcsc.py content",
            "edcsc.py write",
            "edcsc.py push",
            "edcsc.py version",
        ):
            assert command in flat, f"workflow.md never names {command!r}"
        assert "--live" in text
        assert "--payload" in text
        assert "always exits 0" in lowered

    def test_documents_the_payload_shape(self):
        text = _read(WORKFLOW)
        for field in (
            '"blocks"',
            '"theme"',
            '"lines"',
            '"provenance"',
            '"prompted_by"',
            '"model"',
            '"thinking_level"',
        ):
            assert field in text, f"workflow.md misses payload field {field}"
        lowered = _flat(text).lower()
        assert "complete conversation set" in lowered
        assert "default for blocks" in lowered or "top-level provenance" in lowered
        assert "unknown payload keys are ignored" in lowered

    def test_documents_comment_free_family_and_manifest_provenance(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "comment_forbidden" in text
        assert "replace_forbidden" in text
        assert "no comment lines" in lowered or "comment-free" in lowered
        assert "copy-pasteable" in lowered
        assert "verbatim" in lowered
        assert '"provenance"' in text
        assert "prompted_by" in text
        assert "thinking_level" in text
        assert "not part of the fingerprint" in lowered
        assert "null" in text
        assert "safe in the live file" not in lowered
        assert "tolerated in the live file" not in lowered
        assert "two-line attribution" not in lowered
        assert "attribution pair" not in lowered
        assert "Prompted-By" not in text
        assert "Authored-By" not in text

    def test_rules_model_has_nine_keys_and_no_replace_key(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "replace_shipped" not in lowered
        assert "nine keys" in lowered
        for key in (
            "total_conversations",
            "min_turns",
            "max_turns",
            "themes",
            "tone",
            "banned_words",
            "lore_sources",
            "canon_as_reality",
            "language",
        ):
            assert key in text, f"workflow.md misses rules key {key!r}"

    def test_documents_shared_creative_direction_rules_note(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "shared with the station-events family" in lowered
        assert "edcsc.py events rules" in text
        assert "edcsc.py events rules theme-add" in text
        assert "edcsc.py events rules theme-edit" in text
        assert "unchanged" in lowered

    def test_validate_and_status_rows_document_the_new_contract(self):
        text = _read(WORKFLOW)
        lines = text.splitlines()
        validate_row = next(
            line
            for line in lines
            if line.startswith("| `edcsc.py validate")
        )
        assert "comment_forbidden" in validate_row
        assert "replace_forbidden" in validate_row
        assert "either file" in validate_row.lower()
        status_row = next(
            line for line in lines if line.startswith("| `edcsc.py status`")
        )
        lowered = status_row.lower()
        assert "byte" in lowered
        assert "identical to generated" in lowered
        assert "differs from generated" in lowered
        assert "replace" not in lowered

    def test_documents_write_push_and_backup_semantics(self):
        text = _read(WORKFLOW)
        lowered = text.lower()
        assert (
            "<state_dir>/backups/EDCoPilot.SpaceChatter.Custom."
            "<YYYYMMDDTHHMMSS>.txt"
        ) in text
        assert "-1" in text and "-2" in text
        assert "UTC" in text
        assert "backup" in lowered
        assert "verbatim" in lowered
        assert "whole" in lowered
        assert "no backup" in lowered
        assert "untouched" in lowered
        assert "atomic" in lowered or "atomically" in lowered

    def test_documents_newline_bom_and_ascii_rules(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "dominant newline" in lowered
        assert "os.linesep" in text
        assert "UTF-8 without BOM" in text
        assert "utf-8-sig" in lowered
        assert "ASCII" in text
        assert "LF" in text
        assert "CRLF" in text

    def test_documents_closed_before_push_and_restart_after(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "must be closed" in lowered
        assert "restart" in lowered
        assert "the user's action" in lowered
        assert "in-game test" in lowered or "test in game" in lowered

    def test_documents_the_git_flow(self):
        text = _read(WORKFLOW)
        lowered = text.lower()
        assert "context/space-chatter/*" in text
        assert "generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt" in text
        assert "generated/README.md" in text
        assert "feat: space chatter — <summary>" in text
        assert "fix: space chatter — <summary>" in text
        assert "feat: deploy space chatter custom file" in text
        assert (
            "Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>"
            in text
        )
        assert "content repository" in lowered
        assert "runtime deployed-output repository" in lowered
        assert "edcsc.py push --co-author" in text
        assert "git history" in lowered
        assert "never touch git" not in lowered
        assert "never commit the live edcopilot file" not in lowered
        assert "no subprocess calls" not in lowered

    def test_documents_auto_commit_and_non_git_backup_env_note(self):
        text = _read(WORKFLOW)
        lines = text.splitlines()
        env_row = next(
            line for line in lines if line.startswith("| `EDCSC_AUTO_COMMIT`")
        )
        assert "`false`/`0`/`no`/`off`" in env_row
        assert "true" in env_row
        assert "runtime-repository commit" in env_row
        state_row = next(
            line for line in lines if line.startswith("| `EDCSC_STATE_DIR`")
        )
        assert "non-git runtime folder" in state_row.lower()
        assert "<state_dir>/backups" in state_row

    def test_backups_path_row_is_labelled_non_git_only(self):
        lines = _read(WORKFLOW).splitlines()
        row = next(line for line in lines if line.startswith("| backups"))
        assert "non-git runtime folder only" in row.lower()
        assert (
            "<state_dir>/backups/EDCoPilot.SpaceChatter.Custom."
            "<YYYYMMDDTHHMMSS>.txt"
        ) in row

    def test_doctor_and_push_rows_document_runtime_repo_git_behaviour(self):
        lines = _read(WORKFLOW).splitlines()
        doctor_row = next(
            line for line in lines if line.startswith("| `edcsc.py doctor`")
        )
        assert "runtime repo" in doctor_row
        assert "auto-commit" in doctor_row.lower()
        assert "WARN" in doctor_row
        assert "git repository" in doctor_row.lower()
        push_row = next(
            line for line in lines if line.startswith("| `edcsc.py push")
        )
        for phrase in (
            "--co-author",
            "feat: deploy space chatter custom file",
            "dirty",
            "EDCSC_AUTO_COMMIT=false",
            "no-op",
            "no timestamped backup",
        ):
            assert phrase in push_row, f"push row misses {phrase!r}"
        assert "non-git" in push_row.lower()

    def test_documents_runtime_repo_aware_push_and_rollback(self):
        text = _read(WORKFLOW)
        flat = _flat(text)
        lowered = flat.lower()
        assert "--co-author" in text
        assert "feat: deploy space chatter custom file" in text
        assert "Co-authored-by: <value>" in text
        assert "git status --porcelain --untracked-files=all" in flat
        assert "dirty runtime tree" in lowered
        assert "unchanged live file" in lowered
        assert "no write, no backup, no commit" in lowered
        assert "EDCSC_AUTO_COMMIT" in text
        assert "runtime commit: <short-sha>" in flat
        assert (
            "auto-commit disabled: commit the live file in the runtime repository"
            in flat
        )
        assert "backup: <path>" in flat
        assert "no previous live content to back up" in flat
        assert "live file already up to date" in flat
        assert "no backup or commit" in flat
        assert "non-empty" in lowered
        assert "0-byte" in lowered
        assert "git history" in lowered
        assert "subprocess" in lowered
        assert "stdlib" in lowered
        assert "`git` must be on `path`" in lowered
        assert "never staged or committed" in lowered or "never stage" in lowered
        assert "backups" in lowered
        assert "<state_dir>/backups/" in text
        assert "content repository" in lowered
        assert "runtime deployed-output repository" in lowered
        assert "rollback" in lowered

    def test_retired_git_and_backup_claims_are_absent(self):
        lowered = _flat(_read(WORKFLOW)).lower()
        for stale in (
            "never touch git",
            "no subprocess calls",
            "never commit the live edcopilot file",
            "backs up the previous live file",
            "no previous live file to back up",
        ):
            assert stale not in lowered, f"workflow.md still claims {stale!r}"

    def test_documents_top_up_preconditions(self):
        lowered = _flat(_read(WORKFLOW)).lower()
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered
        assert (
            "preserve that block's `provenance` from `edcsc.py content`"
            in lowered
        )
        assert "legacy manifest" in lowered
        assert "silently stamp" in lowered


class TestInterview:
    """The four-phase interview and preview gate."""

    def test_has_exactly_four_phases_in_order(self):
        text = _read(INTERVIEW)
        headings = re.findall(r"(?m)^## PHASE [^\n]+", text)
        expected = [
            "## PHASE 1: MODE & UPDATE",
            "## PHASE 2: CONTENT PLAN",
            "## PHASE 3: VOICE, TONE & LORE RULES",
            "## PHASE 4: PREVIEW",
        ]
        assert headings == expected

    def test_runs_one_phase_at_a_time_prefilled_from_rules_show(self):
        lowered = _lower(INTERVIEW)
        assert "one phase at a time" in lowered
        assert "wait for" in lowered
        assert "edcsc.py rules show" in lowered
        assert "pre-fill" in lowered

    def test_phase_1_asks_mode_and_update(self):
        phase = _phases(_read(INTERVIEW))["PHASE 1: MODE & UPDATE"]
        lowered = _flat(phase).lower()
        assert "replace_shipped" not in lowered
        assert "append-to-shipped" not in lowered
        assert "replace-shipped" not in lowered
        assert "supplement" in lowered
        assert "top-up" in lowered
        assert "default" in lowered
        assert "never trim" in lowered
        assert "full rewrite" in lowered
        assert "edcsc.py content" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask" in lowered
        assert "adjusted rules targets" in lowered

    def test_phase_2_asks_the_content_plan(self):
        phase = _phases(_read(INTERVIEW))["PHASE 2: CONTENT PLAN"]
        lowered = _flat(phase).lower()
        assert "total_conversations" in lowered
        assert "min_turns" in lowered
        assert "max_turns" in lowered
        assert "description" in lowered
        assert "lore" in lowered
        assert "count" in lowered
        assert "percent" in lowered
        assert "edcsc.py rules set" in lowered
        assert "edcsc.py rules theme-add" in lowered
        assert "edcsc.py rules theme-edit" in lowered
        assert "edcsc.py rules theme-remove" in lowered
        assert "edcsc.py rules targets" in lowered

    def test_phase_3_asks_voice_tone_and_lore_rules(self):
        phase = _phases(_read(INTERVIEW))["PHASE 3: VOICE, TONE & LORE RULES"]
        lowered = _flat(phase).lower()
        assert "tone" in lowered
        assert "banned_words" in lowered
        assert "lore_sources" in lowered
        assert "canon_as_reality" in lowered
        assert "literal reality" in lowered
        assert "never a game" in lowered
        assert "simulation" in lowered
        assert "language" in lowered
        assert "edcsc.py rules list-set" in lowered
        assert "edcsc.py rules set" in lowered

    def test_phase_4_is_the_preview_gate(self):
        phase = _phases(_read(INTERVIEW))["PHASE 4: PREVIEW"]
        lowered = _flat(phase).lower()
        assert "1–2" in phase or "1-2" in phase
        assert "sample" in lowered
        assert "major theme" in lowered
        assert "approv" in lowered
        assert "before full generation" in lowered
        assert "do not proceed" in lowered

    def test_never_invent_lore_facts(self):
        lowered = _flat(_read(INTERVIEW)).lower()
        assert "never invent" in lowered
        assert "ask" in lowered


class TestWritingBrief:
    """The make-sense checklist, token fitness, canon and examples."""

    def test_make_sense_checklist(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "make sense" in lowered
        assert "responds to the previous line" in lowered
        assert "non-sequitur" in lowered
        assert "natural close" in lowered
        assert "clear speaker purpose" in lowered
        assert "traffic control" in lowered
        assert "distinct operators" in lowered
        assert "token substitution fitness" in lowered
        assert "read every line aloud" in lowered
        assert "plausible values" in lowered
        assert "theme and lore fidelity" in lowered
        assert "canon as reality" in lowered
        assert "fourth wall" in lowered
        assert "banned words" in lowered
        assert "variety" in lowered
        assert "repeated jokes" in lowered
        assert "ASCII" in text
        assert "turn bounds" in lowered

    def test_canon_as_reality_bans_game_player_simulation_words(self):
        text = _read(WRITING_BRIEF)
        lowered = text.lower()
        assert "game" in lowered
        assert "player" in lowered
        assert "simulation" in lowered
        assert "Elite Dangerous" in text

    def test_has_explicit_good_and_bad_example_conversations(self):
        text = _read(WRITING_BRIEF)
        assert "Good example" in text
        assert "Bad example" in text
        assert text.count("[example]") >= 2
        assert text.count("[\\example]") >= 2
        assert "[<ship1>]" in text
        assert "[<stationname>]" in text
        lowered = text.lower()
        assert "ignores" in lowered or "does not answer" in lowered
        assert "non-sequitur" in lowered


class TestReview:
    """The independent review step: inputs, checklist, severities, fallback."""

    def test_documents_the_fresh_context_reviewer_and_template(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "assets/reviewer-prompt.md" in text
        assert "fresh context" in lowered
        assert "rules file" in lowered
        assert "generated family file" in lowered
        assert "format.md" in text
        assert "writing-brief.md" in text

    def test_checklist_covers_mechanical_and_judgement(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "mechanical" in lowered
        for phrase in (
            "makes sense",
            "characterisation",
            "lore accuracy",
            "token",
            "duplicat",
            "tone",
            "canon as reality",
        ):
            assert phrase in lowered, f"review.md checklist misses {phrase!r}"

    def test_documents_severities_and_finding_format(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "Critical" in text
        assert "Important" in text
        assert "Minor" in text
        assert "severity" in lowered
        assert "conversation" in lowered
        assert "line number" in lowered or "line numbers" in lowered
        assert "suggested fix" in lowered

    def test_documents_verdicts_and_fix_loop(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "Verdict: PASS" in text or "`PASS`" in text
        assert "Verdict: CHANGES REQUIRED" in text or "`CHANGES REQUIRED`" in text
        assert "PASS" in text and "CHANGES REQUIRED" in text
        assert "3 review rounds" in lowered
        assert "re-run" in lowered
        assert "edcsc.py validate" in text
        assert "re-review" in lowered
        assert "unresolved" in lowered
        assert "human" in lowered

    def test_documents_fallback_without_subagent(self):
        lowered = _flat(_read(REVIEW)).lower()
        assert "no subagent" in lowered
        assert "fresh session" in lowered
        assert "explicit checklist" in lowered
        assert "never silent self-approval" in lowered

    def test_checklist_documents_no_comment_rule_and_no_replace_key(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "no comment lines" in lowered
        assert "provenance is in the manifest" in lowered
        assert "two-line attribution" not in lowered
        assert "attribution pair" not in lowered
        assert "replace_shipped" not in lowered

    def test_documents_the_events_review_section(self):
        text = _read(REVIEW)
        assert "assets/events-reviewer-prompt.md" in text
        assert (
            "context/station-events/edcopilot-space-station-chatter.events.rules.json"
            in text
        )
        assert (
            "context/space-chatter/edcopilot-space-chatter.rules.json"
            in text
        )
        assert "edcsc.py events rules targets" in text
        assert "edcsc.py events rules show" in text
        assert "theme balance" in _flat(text).lower()
        assert "quotas" in text
        assert (
            "generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt"
            in text
        )
        assert "events-format.md" in text
        assert "events-writing-brief.md" in text
        assert "events-reviewer-prompt.md" in text


class TestLoreSources:
    """Where the facts come from, and what is out of scope."""

    def test_names_the_local_context_repo_sources(self):
        text = _read(LORE)
        lowered = _flat(text).lower()
        assert "context/systems/*.md" in text
        assert "context/systems/all.rules.toml" in text
        assert "context/space-chatter/" in text
        assert "existing conversation content" in lowered

    def test_names_play_history_and_stable_canon(self):
        lowered = _flat(_read(LORE)).lower()
        assert "play history" in lowered
        assert "stable" in lowered
        assert "elite dangerous canon" in lowered

    def test_forbids_inventing_specific_facts(self):
        lowered = _flat(_read(LORE)).lower()
        assert "never invent" in lowered or "do not invent" in lowered
        assert "names" in lowered
        assert "dates" in lowered
        assert "events" in lowered
        assert "ask" in lowered

    def test_galnet_news_is_out_of_scope(self):
        lowered = _flat(_read(LORE)).lower()
        assert "galnet" in lowered
        assert "out of scope" in lowered
        assert "separate" in lowered
        assert "future skill" in lowered

    def test_names_the_events_family_sources(self):
        text = _read(LORE)
        assert "context/station-events/" in text
        assert (
            "context/space-chatter/edcopilot-space-chatter.rules.json"
            in text
        )
        assert "theme descriptions" in text
        assert "events rules file's theme descriptions" not in text
        assert (
            "generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt"
            in text
        )


class TestEventsFormat:
    """The station-events file format the validator enforces."""

    def test_documents_all_34_tags_in_a_34_row_table(self):
        text = _read(EVENTS_FORMAT)
        rows = [
            line
            for line in text.splitlines()
            if re.match(r"^\| \d+ \|", line)
        ]
        assert len(rows) == 34, f"events-format.md has {len(rows)} tag rows"
        for tag in EVENTS_TAGS:
            assert f"`@{tag}`" in text, (
                f"events-format.md never names tag @{tag}"
            )

    def test_documents_the_three_shape_classes(self):
        text = _read(EVENTS_FORMAT)
        lowered = _flat(text).lower()
        for shape in ("plain", "voice-led", "mixed"):
            assert shape in lowered, (
                f"events-format.md never names shape {shape!r}"
            )
        assert "no voice tags" in lowered
        assert "begin with" in lowered or "starts with" in lowered

    def test_documents_per_event_tokens_voices_and_degrade(self):
        text = _read(EVENTS_FORMAT)
        lowered = _flat(text).lower()
        assert "wiki" in lowered
        assert "master" in lowered
        assert "wiki global" in lowered
        assert "case-insensitive" in lowered
        assert "snapshot" in lowered
        assert "master_missing" in text
        assert "warning" in lowered
        assert "degrade" in lowered or "degraded" in lowered

    def test_documents_attribution_pair_and_replace_format(self):
        text = _read(EVENTS_FORMAT)
        assert "<!-- Prompted-By:" in text
        assert "Prompted-By:" in text
        assert (
            "<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) "
            "using edcopilot-space-station-chatter@<version>"
        ) in text
        assert "REPLACE" in text
        assert "@<OwnedTag>" in text

    def test_documents_filters_probability_and_syntax_exclusions(self):
        text = _read(EVENTS_FORMAT)
        lowered = _flat(text).lower()
        for name in ("ignore_if_economy", "forcetannoy", "allbusiness"):
            assert name in text, f"events-format.md misses filter {name!r}"
        assert "(allbusiness)" in text
        assert "(forcetannoy)" in text
        assert "filter_position" in text
        assert "filter_missing" in text
        assert "filter_banned" in text
        assert "position" in lowered
        assert "after" in lowered
        assert "@StationChatterMisc" in text
        assert "{N}" in text
        assert "[example]" in text
        assert "UPDATEDB" in text

    def test_documents_encoding_master_read_only_and_canon_terms(self):
        text = _read(EVENTS_FORMAT)
        for marker in ("ASCII", "0x20", "0x7E", "UTF-8", "BOM", "utf-8-sig"):
            assert marker in text, f"events-format.md misses {marker!r}"
        lowered = _flat(text).lower()
        assert "read-only" in lowered
        assert "never writes it" in lowered
        for term in (
            "Elite Dangerous",
            "game",
            "gamer",
            "gaming",
            "player",
            "players",
            "simulation",
            "simulated",
            "NPC",
            "NPCs",
            "respawn",
            "gameplay",
            "developer",
            "developers",
        ):
            assert term in text, f"events-format.md misses canon term {term!r}"
        assert "canon_as_reality" in text

    def test_documents_every_validation_code(self):
        text = _read(EVENTS_FORMAT)
        for code in (
            "rules",
            "encoding",
            "outside_block",
            "tag_unknown",
            "tag_duplicate",
            "updatedb_forbidden",
            "example_wrapper",
            "attribution_missing",
            "attribution_invalid",
            "tag_conflict",
            "replace_unexpected",
            "replace_missing",
            "replace_position",
            "voice_shape",
            "voice_unknown",
            "voice_name",
            "filter_unknown",
            "filter_position",
            "filter_missing",
            "filter_banned",
            "probability_forbidden",
            "token_unknown",
            "count_tag",
            "duplicate",
            "banned_word",
            "canon_meta",
            "ascii",
            "master_missing",
        ):
            assert code in text, f"events-format.md misses code {code!r}"

    def test_links_to_sibling_references(self):
        text = _read(EVENTS_FORMAT)
        for target in (WORKFLOW, WRITING_BRIEF, LORE):
            assert f"]({target})" in text, (
                f"events-format.md never links to {target}"
            )

    def test_documents_content_refuses_attribution_findings(self):
        text = _read(EVENTS_FORMAT)
        flat = _flat(text)
        lowered = flat.lower()
        assert "events content" in lowered
        assert "attribution_missing" in text
        assert "attribution_invalid" in text
        assert "exits 1" in lowered
        assert "no json" in lowered
        assert "full rewrite" in lowered
        assert "provenance: null" not in text

    def test_documents_outside_block_blank_line_rule(self):
        text = _read(EVENTS_FORMAT)
        lowered = _flat(text).lower()
        assert "blank line closes the current tag block" in lowered
        row = next(
            line
            for line in text.splitlines()
            if line.startswith("| `outside_block`")
        )
        assert "after a blank line closed a block" in row.lower()

    def test_tag_table_lists_the_validator_voice_sets(self):
        text = _read(EVENTS_FORMAT)
        row = next(
            line
            for line in text.splitlines()
            if "`@SocialSpaceChatterPARKED`" in line
        )
        assert "ship1, ship2, ship3" in row
        ads_row = next(
            line
            for line in text.splitlines()
            if "`@SocialSpaceChatterAds`" in line
        )
        assert "Advoice4" not in ads_row


class TestEventsWorkflow:
    """Events environment, paths, commands, payload, push and runtime git."""

    def test_documents_the_environment_variables_and_paths(self):
        text = _read(EVENTS_WORKFLOW)
        for name in (
            "EDCSC_EDCOPILOT_ROOT",
            "EDCG_EDCOPILOT_ROOT",
            "EDCSC_CONTENT_ROOT",
            "EDCG_CONTENT_DEFINITIONS_ROOT",
            "EDCSC_STATE_DIR",
            "EDCSC_AUTO_COMMIT",
        ):
            assert name in text, f"events-workflow.md misses {name!r}"
        for path in (
            "context/station-events/edcopilot-space-station-chatter.events.rules.json",
            "generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt",
            "generated/README.md",
            "User custom files/EDCoPilot.SpeechExtensions.Custom.txt",
            "working/EDCoPilot.SpeechExtensions.txt",
            "<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom."
            "<YYYYMMDDTHHMMSS>.txt",
        ):
            assert path in text, f"events-workflow.md misses path {path!r}"

    def test_documents_the_events_rules_model_and_defaults(self):
        text = _read(EVENTS_WORKFLOW)
        for key in (
            "replace_shipped",
            "target_total",
            "target_overrides",
            "themes",
            "tone",
            "banned_words",
            "lore_sources",
            "canon_as_reality",
            "language",
        ):
            assert key in text, f"events-workflow.md misses rules key {key!r}"
        assert '"pattern"' in text or "pattern" in text
        assert "count" in text
        lowered = _flat(text).lower()
        assert "defaults before configuration" in lowered
        assert "`replace_shipped` is `false`" in text
        assert "`target_total` is `null`" in text
        assert "`canon_as_reality` is `true`" in text
        assert '`language` is `"English"`' in text

    def test_documents_shared_rules_theme_balance_and_legacy_tolerance(self):
        text = _read(EVENTS_WORKFLOW)
        lowered = _flat(text).lower()
        assert (
            "context/space-chatter/edcopilot-space-chatter.rules.json"
            in text
        )
        assert "three keys" in lowered
        assert "merged" in lowered
        assert "theme balance" in lowered
        assert "largest" in lowered and "remainder" in lowered
        assert "total_conversations" in text
        assert "themed phrases" in lowered
        assert "edcsc.py events rules targets" in text
        assert "--count" in text and "--percent" in text
        assert "legacy" in lowered
        assert "corrupt" in lowered and "shared" in lowered
        for prefix in (
            "| `edcsc.py events rules theme-add",
            "| `edcsc.py events rules theme-edit",
            "| `edcsc.py events rules theme-remove",
        ):
            row = next(
                line for line in text.splitlines() if line.startswith(prefix)
            )
            assert "corrupt shared rules" in row, (
                f"{prefix} row misses the corrupt shared rules exit code"
            )

    def test_documents_every_events_command_and_exit_codes(self):
        text = _read(EVENTS_WORKFLOW)
        flat = _flat(text)
        lowered = text.lower()
        assert "0 success" in lowered
        assert "1 refused/findings" in lowered
        assert "2 usage error" in lowered
        for command in (
            "edcsc.py doctor",
            "edcsc.py events rules show",
            "edcsc.py events rules set",
            "edcsc.py events rules list-set",
            "edcsc.py events rules target-add",
            "edcsc.py events rules target-remove",
            "edcsc.py events rules targets",
            "edcsc.py events rules theme-add",
            "edcsc.py events rules theme-edit",
            "edcsc.py events rules theme-remove",
            "edcsc.py events validate",
            "edcsc.py events content",
            "edcsc.py events write",
            "edcsc.py events push",
            "edcsc.py events status",
            "edcsc.py version",
        ):
            assert command in flat, (
                f"events-workflow.md never names {command!r}"
            )
        assert "--live" in text
        assert "--payload" in text
        assert "--co-author" in text
        assert "always exits 0" in lowered

    def test_documents_the_payload_shape(self):
        text = _read(EVENTS_WORKFLOW)
        for field in (
            '"blocks"',
            '"tag"',
            '"lines"',
            '"provenance"',
            '"prompted_by"',
            '"model"',
            '"thinking_level"',
        ):
            assert field in text, f"events-workflow.md misses payload field {field}"
        lowered = _flat(text).lower()
        assert "complete content set" in lowered
        assert "unknown payload keys are ignored" in lowered

    def test_documents_surgical_merge_semantics(self):
        text = _read(EVENTS_WORKFLOW)
        lowered = _flat(text).lower()
        assert "append the block" in lowered
        assert "in place" in lowered
        assert "target 0" in lowered
        assert "refuse" in lowered
        assert "System-Colonization" in text
        assert "NPC-Phrases" in text
        assert "preserved verbatim" in lowered
        assert "consecutive" in lowered
        assert "comment run" in lowered
        assert "user comment" in lowered
        assert "feat: deploy station events custom file" in text
        assert "no-op" in lowered
        assert "no write, no backup, no commit" in lowered

    def test_documents_backups_runtime_commit_and_no_op(self):
        text = _read(EVENTS_WORKFLOW)
        flat = _flat(text)
        lowered = flat.lower()
        assert (
            "<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom."
            "<YYYYMMDDTHHMMSS>.txt"
        ) in text
        assert "UTC" in text
        assert "-1" in text and "-2" in text
        assert "feat: deploy station events custom file" in text
        assert "Co-authored-by: <value>" in text
        assert "EDCSC_AUTO_COMMIT" in text
        assert "runtime commit: <short-sha>" in flat
        assert (
            "auto-commit disabled: commit the live file in the runtime repository"
            in flat
        )
        assert "backup: <path>" in flat
        assert "no previous live content to back up" in flat
        assert "live station-events blocks already up to date" in flat
        assert "no backup or commit" in flat
        assert "dirty" in lowered
        assert "git status --porcelain --untracked-files=all" in flat
        assert "subprocess" in lowered
        assert "git history" in lowered

    def test_documents_top_up_provenance_ruling_and_closed_restart(self):
        text = _read(EVENTS_WORKFLOW)
        lowered = _flat(text).lower()
        assert "top-up provenance ruling" in lowered
        assert "carried over unchanged keeps its parsed provenance" in lowered
        assert (
            "stamped with the current payload's provenance" in lowered
        )
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered
        assert "must be closed" in lowered
        assert "restart" in lowered
        assert "the user's action" in lowered
        assert "in-game test" in lowered or "test station events in game" in lowered
        assert "`events content` refuses" in lowered
        assert "exits 1 with no json" in lowered
        assert "provenance: null" not in _read(EVENTS_WORKFLOW)

    def test_content_row_documents_attribution_refusal_exit(self):
        lines = _read(EVENTS_WORKFLOW).splitlines()
        row = next(
            line
            for line in lines
            if line.startswith("| `edcsc.py events content`")
        )
        lowered = row.lower()
        assert "missing or invalid attribution pair" in lowered
        assert "exits 1 with no json" in lowered
        assert "full rewrite" in lowered

    def test_documents_status_and_doctor_lines(self):
        text = _read(EVENTS_WORKFLOW)
        lowered = _flat(text).lower()
        for line in (
            "events rules",
            "events generated",
            "speech extensions master",
            "speech extensions live",
        ):
            assert line in lowered, f"events-workflow.md misses {line!r}"
        assert "not configured" in lowered
        assert "in sync with generated" in lowered
        assert "differs from generated" in lowered
        assert "always exits 0" in lowered

    def test_links_to_sibling_references(self):
        text = _read(EVENTS_WORKFLOW)
        for target in (EVENTS_FORMAT, EVENTS_INTERVIEW, EVENTS_WRITING_BRIEF):
            assert f"]({target})" in text, (
                f"events-workflow.md never links to {target}"
            )


class TestEventsInterview:
    """The station-events four-phase interview and preview gate."""

    def test_has_exactly_four_phases_in_order(self):
        text = _read(EVENTS_INTERVIEW)
        headings = re.findall(r"(?m)^## PHASE [^\n]+", text)
        expected = [
            "## PHASE 1: MODE & UPDATE",
            "## PHASE 2: CONTENT PLAN",
            "## PHASE 3: VOICE, TONE & LORE RULES",
            "## PHASE 4: PREVIEW",
        ]
        assert headings == expected

    def test_runs_one_phase_at_a_time_prefilled_from_events_rules_show(self):
        lowered = _lower(EVENTS_INTERVIEW)
        assert "one phase at a time" in lowered
        assert "wait for" in lowered
        assert "edcsc.py events rules show" in lowered
        assert "pre-fill" in lowered

    def test_phase_1_asks_mode_update_and_replace_shipped(self):
        phase = _phases(_read(EVENTS_INTERVIEW))["PHASE 1: MODE & UPDATE"]
        lowered = _flat(phase).lower()
        assert "replace_shipped" in lowered
        assert "supplement" in lowered
        assert "REPLACE" in phase
        assert "top-up" in lowered
        assert "default" in lowered
        assert "never trim" in lowered
        assert "full rewrite" in lowered
        assert "edcsc.py events content" in lowered
        assert "exceeds a target" in lowered
        assert "stop and ask" in lowered
        assert "adjusted rules targets" in lowered or "adjusted targets" in lowered

    def test_phase_2_asks_the_content_plan(self):
        phase = _phases(_read(EVENTS_INTERVIEW))["PHASE 2: CONTENT PLAN"]
        lowered = _flat(phase).lower()
        assert "target_total" in lowered
        assert "null" in lowered and "no target configured" in lowered
        assert "accepts integers >= 0 only" in lowered
        assert "target_overrides" in lowered or "target override" in lowered
        assert "target-add" in lowered
        assert "target-remove" in lowered
        assert "0" in phase and "excludes" in lowered
        assert "theme-add" in lowered
        assert "theme-edit" in lowered
        assert "theme-remove" in lowered
        assert "edcsc.py events rules targets" in lowered
        assert "shared with space chatter" in lowered
        assert "theme balance" in lowered
        assert "quota" in lowered
        assert "--count" in phase and "--percent" in phase

    def test_phase_3_asks_voice_tone_and_lore_rules(self):
        phase = _phases(_read(EVENTS_INTERVIEW))["PHASE 3: VOICE, TONE & LORE RULES"]
        lowered = _flat(phase).lower()
        assert "shared" in lowered
        assert "both families" in lowered
        assert "tone" in lowered
        assert "banned_words" in lowered
        assert "lore_sources" in lowered
        assert "canon_as_reality" in lowered
        assert "literal reality" in lowered
        assert "never a game" in lowered
        assert "simulation" in lowered
        assert "language" in lowered
        assert "edcsc.py events rules list-set" in lowered
        assert "edcsc.py events rules set" in lowered

    def test_phase_4_is_the_preview_gate(self):
        phase = _phases(_read(EVENTS_INTERVIEW))["PHASE 4: PREVIEW"]
        lowered = _flat(phase).lower()
        assert "1–2" in phase or "1-2" in phase
        assert "sample" in lowered
        assert "major tag" in lowered
        assert "approv" in lowered
        assert "before full generation" in lowered
        assert "do not proceed" in lowered
        assert "shared themes" in lowered
        assert "theme balance" in lowered
        assert "quota" in lowered
        assert "edcsc.py events rules targets" in lowered
        assert "zero-quota" in lowered

    def test_never_invent_lore_facts(self):
        lowered = _flat(_read(EVENTS_INTERVIEW)).lower()
        assert "never invent" in lowered
        assert "ask" in lowered

    def test_links_to_sibling_references(self):
        text = _read(EVENTS_INTERVIEW)
        for target in (EVENTS_FORMAT, EVENTS_WORKFLOW, EVENTS_WRITING_BRIEF, LORE):
            assert f"]({target})" in text, (
                f"events-interview.md never links to {target}"
            )


class TestEventsWritingBrief:
    """The station-events make-sense checklist, conventions and examples."""

    def test_make_sense_checklist(self):
        text = _read(EVENTS_WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "make sense" in lowered
        assert "fits its event" in lowered or "line fits its event" in lowered
        assert "voices in character" in lowered
        assert "reads as an exchange" in lowered
        assert "token substitution fitness" in lowered
        assert "literal prose" in lowered
        assert "documented tokens" in lowered
        assert "master shape" in lowered
        assert "filters" in lowered
        assert "{N}" in text
        assert "no helper-token library" in lowered
        assert "canon as reality" in lowered
        assert "banned words" in lowered
        assert "ASCII" in text
        assert "no duplicates" in lowered or "near-duplicates" in lowered

    def test_advoice_numbering_convention(self):
        text = _read(EVENTS_WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "@socialspacechatterads" in lowered
        assert "<AdVoice2>" in text and "<AdVoice6>" in text
        assert "<AdVoice1>" in text
        assert "<AdVoice7>" in text
        assert "<AdVoice9>" in text
        assert "@SocialSpaceTopicalAnnouncements" in text
        assert "@SocialSpaceTopicalAnnouncementsPREVIOUS" in text

    def test_canon_as_reality_bans_game_player_simulation_words(self):
        text = _read(EVENTS_WRITING_BRIEF)
        lowered = text.lower()
        assert "game" in lowered
        assert "player" in lowered
        assert "simulation" in lowered
        assert "Elite Dangerous" in text
        assert "fourth wall" in lowered

    def test_has_explicit_good_and_bad_examples(self):
        text = _read(EVENTS_WRITING_BRIEF)
        assert "Good example" in text
        assert "Bad example" in text
        assert "@StationChatterDockingRequest" in text
        assert "@SocialSpaceChatterAds" in text
        assert "@ConstructionStationChatter" in text
        assert "Why it works" in text
        assert "Why it fails" in text
        lowered = text.lower()
        assert "non-sequitur" in lowered or "does not" in lowered

    def test_documents_sample_sizes(self):
        lowered = _flat(_read(EVENTS_WRITING_BRIEF)).lower()
        assert "preview" in lowered
        assert "1–2" in lowered or "1-2" in lowered
        assert "major tag" in lowered
        assert "never pad" in lowered

    def test_documents_theme_balance_rule(self):
        text = _read(EVENTS_WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "theme balance" in lowered
        assert "edcsc.py events rules targets" in text
        assert "quota" in lowered
        assert "validator" in lowered
        assert "reviewer" in lowered
        assert "zero-quota" in lowered

    def test_good_example_validates_clean_and_keeps_dialogues_single_line(self):
        blocks = _example_blocks("Good example")
        assert set(blocks) == {
            "StationChatterDockingRequest",
            "SocialSpaceChatterAds",
            "SocialSpaceChatter",
            "ConstructionStationChatter",
        }
        for tag, lines in blocks.items():
            assert len(lines) == 1, (
                f"Good example @{tag} must be one phrase line"
            )
        voice_re = re.compile(r"\[<[^>]+>\]")
        for tag in ("SocialSpaceChatter", "ConstructionStationChatter"):
            assert len(voice_re.findall(blocks[tag][0])) >= 2, (
                f"Good example @{tag} must put its exchange on one line"
            )
        errors = [
            finding
            for finding in _validate_example_blocks(blocks)
            if finding.level == "error"
        ]
        assert errors == [], [f"{f.code}: {f.message}" for f in errors]

    def test_bad_example_claims_match_validator_findings(self):
        blocks = _example_blocks("Bad example")
        findings = _validate_example_blocks(blocks)
        codes_by_tag: dict[str, set[str]] = {}
        for finding in findings:
            match = re.search(r"@([A-Za-z0-9_]+)", finding.message)
            if match:
                codes_by_tag.setdefault(match.group(1), set()).add(
                    finding.code
                )
        expected = {
            "SocialSpaceChatterAds": {"canon_meta"},
            "SocialSpaceTopicalAnnouncements": {"filter_missing"},
            "StationChatterDockingRequest": {
                "voice_shape",
                "filter_position",
                "voice_unknown",
            },
            "StationChatterMisc": {"probability_forbidden", "canon_meta"},
        }
        for tag, wanted in expected.items():
            missing = wanted - codes_by_tag.get(tag, set())
            assert not missing, (
                f"Bad example @{tag} findings "
                f"{sorted(codes_by_tag.get(tag, set()))} miss "
                f"{sorted(missing)}"
            )


class TestSkillMdEventsReferences:
    """The new events references and assets are linked from SKILL.md."""

    def test_skill_md_links_every_events_reference_and_asset(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        for target in EVENTS_REFERENCES:
            assert f"](references/{target})" in text, (
                f"SKILL.md never links to references/{target}"
            )
        assert "](assets/events-rules-example.json)" in text
        assert "](assets/events-reviewer-prompt.md)" in text


class TestReferenceCrossLinks:
    """Every reference is reachable and every relative link resolves."""

    @pytest.mark.parametrize(
        "path",
        sorted(REFERENCES.glob("*.md")),
        ids=lambda path: path.name,
    )
    def test_every_relative_markdown_link_resolves(self, path: Path):
        text = path.read_text(encoding="utf-8")
        targets = REFERENCE_LINK_RE.findall(text)
        assert targets, f"{path.name} links to no other markdown file"
        for target in targets:
            if "://" in target:
                continue
            resolved = (path.parent / target).resolve()
            assert resolved.is_file(), (
                f"{path.name} links to a missing file: {target}"
            )

    @pytest.mark.parametrize("name", ALL_REFERENCES)
    def test_each_reference_links_to_at_least_one_other_reference(self, name: str):
        path = REFERENCES / name
        text = path.read_text(encoding="utf-8")
        linked = {
            (path.parent / target).resolve()
            for target in REFERENCE_LINK_RE.findall(text)
            if "://" not in target
        }
        others = {
            (REFERENCES / other).resolve()
            for other in ALL_REFERENCES
            if other != name
        }
        assert linked & others, f"{name} links to no other reference"


class TestCrossDocumentContract:
    """Contract phrases that must hold across SKILL.md and the references."""

    def _all_docs(self) -> str:
        texts = [SKILL_MD.read_text(encoding="utf-8")]
        texts += [
            path.read_text(encoding="utf-8")
            for path in sorted(REFERENCES.glob("*.md"))
        ]
        return "\n".join(texts)

    def _space_chatter_docs(self) -> str:
        """The six Space Chatter references only.

        The station-events family legitimately uses REPLACE, attribution
        comment lines and replace_shipped, so the Space Chatter retired-term
        list must not scan the events references. SKILL.md now documents both
        families and its retired-term guard lives in test_skill_md.py.
        """
        texts = [
            (REFERENCES / name).read_text(encoding="utf-8")
            for name in SPACE_CHATTER_REFERENCES
        ]
        return "\n".join(texts)

    def test_rules_list_set_and_theme_edit_are_documented(self):
        flat = _flat(self._all_docs())
        assert "edcsc.py rules list-set" in flat
        assert "edcsc.py rules theme-edit" in flat

    def test_never_trim_and_the_over_target_removed_theme_stop_rule(self):
        lowered = _flat(self._all_docs()).lower()
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered

    def test_no_retired_comment_or_replace_claims_in_the_docs(self):
        lowered = _flat(self._space_chatter_docs()).lower()
        for stale in (
            "safe in the live file",
            "tolerated in the live file",
            "attribution_missing",
            "<!-- prompted-by",
            "<!-- authored-by",
            "using edcopilot-space-chatter@",
            "replace_shipped",
            "replace_in_block",
            "replace_missing",
            "replace_misplaced",
            "replace_unexpected",
            "two-line attribution",
            "append-to-shipped",
            "replace-shipped",
        ):
            assert stale not in lowered, (
                f"skill docs still mention retired term {stale!r}"
            )

    def test_two_repo_runtime_git_contract_holds_across_docs(self):
        all_docs = _flat(self._all_docs()).lower()
        assert "edcsc_auto_commit" in all_docs
        assert "--co-author" in all_docs
        assert "feat: deploy space chatter custom file" in all_docs
        assert "runtime deployed-output repository" in all_docs
        assert "git history" in all_docs
        assert "never run `edcsc.py push` before the review gate" in all_docs
        for stale in (
            "never touch git",
            "never commit the live edcopilot file",
            "backs up the previous live file",
            "no previous live file to back up",
        ):
            assert stale not in all_docs, (
                f"skill docs still claim retired git/backup wording {stale!r}"
            )

    def test_every_environment_variable_the_code_reads_is_documented(self):
        source = (
            SKILL_DIR
            / "scripts"
            / "edcsc"
            / "common"
            / "config.py"
        ).read_text(encoding="utf-8")
        names = set(re.findall(r"EDCSC_[A-Z_]+", source))
        names |= set(re.findall(r"EDCG_[A-Z_]+", source))
        assert names, "config.py reads no EDCSC_*/EDCG_* variables"
        workflow = _read(WORKFLOW)
        missing = sorted(name for name in names if name not in workflow)
        assert not missing, (
            f"workflow.md does not document environment variables: {missing}"
        )
