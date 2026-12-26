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
    / "edcopilot-space-chatter"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"

INTERVIEW = "interview.md"
WRITING_BRIEF = "writing-brief.md"
REVIEW = "review.md"
WORKFLOW = "workflow.md"
FORMAT = "format.md"
LORE = "lore-sources.md"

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

    @pytest.mark.parametrize(
        "name",
        [FORMAT, INTERVIEW, LORE, REVIEW, WORKFLOW, WRITING_BRIEF],
    )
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
            for other in (
                FORMAT,
                INTERVIEW,
                LORE,
                REVIEW,
                WORKFLOW,
                WRITING_BRIEF,
            )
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
        lowered = _flat(self._all_docs()).lower()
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
