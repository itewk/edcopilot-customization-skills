"""Content tests for the copilot-events skill's seven references.

Each reference has one subject and carries the contract phrases the workflow
relies on: the owned-tag audit (``audit.md``), the format, filters, tokens
and validation codes (``format.md``), the environment/path/command reference,
rules model, surgical push and git flow (``workflow.md``), the four-phase
interview (``interview.md``), the make-sense writing brief
(``writing-brief.md``), the independent review loop (``review.md``) and the
lore sources (``lore-sources.md``). Every relative markdown link must
resolve and every reference must link to at least one other reference.
"""

import re
from pathlib import Path

import pytest

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-copilot-events"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"

FORMAT = "format.md"
AUDIT = "audit.md"
WORKFLOW = "workflow.md"
INTERVIEW = "interview.md"
WRITING_BRIEF = "writing-brief.md"
REVIEW = "review.md"
LORE = "lore-sources.md"

ALL_REFERENCES = (
    AUDIT,
    FORMAT,
    INTERVIEW,
    LORE,
    REVIEW,
    WORKFLOW,
    WRITING_BRIEF,
)

KNOWN_FILTERS = (
    "allbusiness",
    "profanity",
    "dislikesmining",
    "flirt",
    "innuendo",
    "alcohol",
    "vegan",
    "notranslate",
    "crime_neutral",
    "crime_dislike",
    "crime_like",
    "toughlove",
    "CMDRisMale",
    "CMDRisFemale",
    "AIisMale",
    "AIisFemale",
    "XenoStance_Anti",
    "XenoStance_Peace",
    "XenoStance_Pro",
    "homesystem",
    "nothomesystem",
)

WIKI_GLOBAL_TOKENS = (
    "Commander",
    "Nice",
    "cmdrname",
    "cmdraddress",
    "myshipname",
    "fuellevels",
    "starsystem",
    "randomstarsystem",
    "stationname",
    "fcCaptain",
    "fcRefuel",
    "fcRepair",
    "fcRearm",
    "fcCommodities",
    "fcVoucherRedemption",
    "fcExploration",
    "fcShipyard",
    "fcOutfitting",
    "fcCarrierFuel",
    "fcBlackMarket",
    "fcVistaGenomics",
    "fcPioneerSupplies",
    "fcBartender",
    "shipAIName",
    "mycallsign",
    "callsign",
    "othercallsign",
    "flightnum",
    "shipCorporation",
    "shipCorpShipType",
    "localdestination",
)

CANON_TERMS = (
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
)

DELIVERY_TOKENS = (
    "LAUGH",
    "SIGH",
    "BREATH",
    "CLEARTHROAT",
    "COUGH",
    "YAWN",
)

VALIDATION_CODES = (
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
    "filter_unknown",
    "filter_position",
    "filter_unplanned",
    "filter_count",
    "delivery_token_forbidden",
    "probability_forbidden",
    "token_unknown",
    "count_tag",
    "duplicate",
    "banned_word",
    "canon_meta",
    "ascii",
    "master_missing",
)

WIKI_GROUPS = {
    "General and Startup Events": 7,
    "Startup & Shutdown Events": 6,
    "Trade & Market Events": 4,
    "Route & Plotting Events": 5,
    "Supercharging Events": 2,
    "Damage & Hull Warnings": 4,
    "Exploration Events": 12,
    "System Info Events": 3,
    "Body events": 5,
    "Friends & Social Events": 4,
    "Mining Events": 16,
    "Exo-Biology & Species Scans": 38,
    "Thargoid Events": 13,
    "Fuel and Synthesis Events": 10,
    "Reminder Events": 21,
    "Bounty & Crime Events": 12,
    "On-Foot Combat": 2,
    "Docking & Starport Events": 7,
    "Death Events": 5,
    "Combat & Pilot Scans": 16,
    "Powerplay Events": 17,
}

NON_EDIE_WIKI_TAGS = (
    "EDCoPilotPromotionAnnouncement",
    "ShipCorpList",
    "WelcomeStrongholdCarrierAllied",
    "StationDockedControlledByOwnFaction",
)

MASTER_CONTROL_TAGS = (
    "CustomStationFarewell",
    "CustomStationLaunchResponse",
    "CustomLinerReminder",
)

SQUADRON_CARRIER_TAGS = (
    "SquadronCarrierWelcome",
    "SquadronCarrierDockingGranted",
    "SquadronCarrierMemberOnDeck",
    "SquadronCarrierWelcomeReturn",
    "SquadronCarrierLaunch",
    "SquadonCarrierExitFireZone",
)

MASTER_ONLY_TAGS = (
    "CustomCoPilotStandBy",
    "WhiteDwarfWarning",
    "EventFrameShiftDriveCharging",
    "EventFrameShiftDriveCooldownComplete",
    "CustomWarning1",
    "CustomWarning2",
    "CustomScanNotification",
    "CustomScanAction",
    "CustomScanDetected",
    "CustomScanDetected2",
    "BoardShipFromSRV",
    "BoardShipFromNomad",
    "JoinedTelepresenceSession",
    "LeftTelepresenceSession",
    "CrewmateLeftTelepresenceSession",
    "ConfirmScanForBios",
    "RecalledShipTouchedDown",
    "cc-initial",
    "cc-nogo",
    "cc-nowwhat",
    "CourseCancelled",
    "CustomDislikesMurderComment",
    "CustomAlreadyDiscoveredProfanity",
    "CustomGuidanceComputerLocked",
    "CustomInterceptorKillsPost",
    "CustomStronghold",
    "BookmarkedMissionSystem",
    "Crime_stationTamperingMinor",
    "RemainingNeutronWaypointsAndJumpsInRoute",
    "FSSTerraformable_AlsoLandableWithAtmo",
    "FSSTerraformableLandable_AlreadyDiscoveredComment",
    "ExoThirdSampleCompletedMultiSample",
    "ExoPartialScanCompletedDistanceNotKnownMultiSample",
    "ExoNonCannonSpecies",
    "ExoNonCannonSpeciesNoEDMC",
)

ENV_VARS = (
    "EDCPE_CONTENT_ROOT",
    "EDCG_CONTENT_DEFINITIONS_ROOT",
    "EDCPE_EDCOPILOT_ROOT",
    "EDCG_EDCOPILOT_ROOT",
    "EDCPE_STATE_DIR",
    "EDCPE_AUTO_COMMIT",
    "EDCPE_PROFILE",
)

COMMANDS = (
    "edcpe.py doctor",
    "edcpe.py profile list",
    "edcpe.py profile new",
    "edcpe.py profile use",
    "edcpe.py rules show",
    "edcpe.py rules set",
    "edcpe.py rules list-set",
    "edcpe.py rules target-add",
    "edcpe.py rules target-remove",
    "edcpe.py rules targets",
    "edcpe.py rules theme-add",
    "edcpe.py rules theme-edit",
    "edcpe.py rules theme-remove",
    "edcpe.py rules filter-add",
    "edcpe.py rules filter-edit",
    "edcpe.py rules filter-remove",
    "edcpe.py status",
    "edcpe.py content",
    "edcpe.py validate",
    "edcpe.py validate --live",
    "edcpe.py filter-report",
    "edcpe.py write --payload",
    "edcpe.py push --co-author",
    "edcpe.py version",
)

REFERENCE_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(?:#[^)]*)?\)")


def _read(name: str) -> str:
    path = REFERENCES / name
    assert path.is_file(), f"missing reference file: {path}"
    return path.read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _phases(text: str) -> dict[str, str]:
    """Split a reference at its ``## PHASE ...`` headings."""
    parts = re.split(r"(?m)^## (PHASE [^\n]+)\n", text)
    return {
        parts[index].strip(): parts[index + 1]
        for index in range(1, len(parts), 2)
    }


def _section(text: str, heading: str) -> str:
    pattern = rf"(?m)^## {re.escape(heading)}\n(.*?)(?=^## |\Z)"
    match = re.search(pattern, text, re.DOTALL)
    assert match, f"missing section {heading!r}"
    return match.group(1)


class TestAudit:
    """The owned-tag audit: coverage, exclusions, additions and out-of-scope."""

    def test_documents_the_coverage_table_and_209_unique_wiki_tags(self):
        text = _read(AUDIT)
        assert "209" in text
        assert "21 wiki" in text.lower() or "21 groups" in text.lower()
        for group, count in WIKI_GROUPS.items():
            assert f"| {group} | {count}" in text, (
                f"audit.md misses coverage row {group} = {count}"
            )
        assert sum(WIKI_GROUPS.values()) == 209
        assert "333" in text
        assert "35" in text and "90" in text

    def test_documents_the_excluded_non_edie_wiki_tags_and_reasons(self):
        text = _read(AUDIT)
        for tag in NON_EDIE_WIKI_TAGS:
            assert tag in text, f"audit.md misses excluded wiki tag @{tag}"
        lowered = _flat(text).lower()
        assert "edcp does not read this out" in lowered
        assert "token pool" in lowered
        assert "stronghold-carrier" in lowered or "stronghold carrier" in lowered
        assert "station-chatter placeholder" in lowered or "station chatter" in lowered

    def test_documents_the_master_control_and_liner_exclusions(self):
        text = _read(AUDIT)
        for tag in MASTER_CONTROL_TAGS:
            assert tag in text, f"audit.md misses excluded master tag @{tag}"
        lowered = _flat(text).lower()
        assert "launch-farewell" in lowered or "launch farewell" in lowered
        assert "launch response" in lowered
        assert "cruise-liner tannoy" in lowered or "cruise liner tannoy" in lowered
        assert "not edie speech" in lowered or "non-edie speech" in lowered

    def test_documents_the_squadron_carrier_tags_and_backlog_note(self):
        text = _read(AUDIT)
        for tag in SQUADRON_CARRIER_TAGS:
            assert tag in text, f"audit.md misses @{tag}"
        lowered = _flat(text).lower()
        assert "backlog" in lowered
        assert "squadron carrier" in lowered

    def test_documents_all_35_included_master_only_tags(self):
        text = _read(AUDIT)
        assert len(MASTER_ONLY_TAGS) == 35
        assert "35" in text
        for tag in MASTER_ONLY_TAGS:
            assert f"@{tag}" in text, f"audit.md misses master-only tag @{tag}"

    def test_documents_spelling_and_alias_notes(self):
        text = _read(AUDIT)
        lowered = _flat(text).lower()
        assert "@MurderedNthTimeToday" in text
        assert "@MurderedNthToday" in text
        assert "alias" in lowered or "maps to" in lowered
        for tag in (
            "@ExoNonCanonnSpecies",
            "@ExoNonCanonnSpeciesNoEDMC",
            "@ExoNonCannonSpecies",
            "@ExoNonCannonSpeciesNoEDMC",
        ):
            assert tag in text, f"audit.md misses spelling variant {tag}"
        assert "@FSSSignalCountAnnouncement" in text
        assert "wiki-only" in lowered

    def test_documents_the_90_event_sample_tags(self):
        text = _read(AUDIT)
        lowered = _flat(text).lower()
        assert "90" in text
        assert "C:\\EDCoPilot\\sounds\\User Samples" in text
        assert "EventFrameShiftDriveCharging" in text
        assert "shared" in lowered
        assert "@EventFSDCooldownComplete" in text
        assert "@EventFrameShiftDriveCooldownComplete" in text
        assert "@EventDropAtStation - Coriolis" in text
        assert "spaces" in lowered and "hyphens" in lowered
        assert "@EventBattleStations" in text
        assert "@EventWanted" in text

    def test_documents_out_of_scope_surfaces(self):
        text = _read(AUDIT)
        lowered = _flat(text).lower()
        assert "@Associate:" in text
        assert "@FriendOnline<name>" in text
        assert "@FriendOffline<name>" in text
        assert "IfDateIsMM-DD" in text
        assert "@CustomValentinesComment" in text
        assert "@ExoCommentOnBio-" in text
        assert "@RandomShipName" in text
        assert "user-defined tokens" in lowered
        assert "out of scope" in lowered

    def test_documents_the_snapshot_dates(self):
        text = _read(AUDIT)
        assert "2026-12-29" in text
        assert "EDCoPilot.SpeechExtensions.txt" in text

    def test_links_to_sibling_references(self):
        text = _read(AUDIT)
        for target in (FORMAT, WORKFLOW, WRITING_BRIEF):
            assert f"]({target})" in text, f"audit.md never links to {target}"


class TestFormat:
    """Format, filters, tokens, attribution, encoding and validation codes."""

    def test_documents_the_333_tag_ownership_summary_and_audit_pointer(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "333" in text
        assert "209" in text and "35" in text and "90" in text
        assert "audit.md" in text
        assert "owned" in lowered

    def test_documents_the_plain_shape_and_no_voice_tags(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "plain" in lowered
        assert "voice_shape" in text
        assert "[<voice>]" in text
        assert "no voice" in lowered or "must not carry a voice" in lowered

    def test_documents_all_21_filters_with_setting_bindings(self):
        text = _read(FORMAT)
        for name in KNOWN_FILTERS:
            assert name in text, f"format.md misses filter {name}"
        lowered = _flat(text).lower()
        for binding in (
            "all business mode",
            "profanity mode",
            "dislikes mining",
            "sweetheart mode",
            "flirt",
            "innuendo",
            "alcohol free",
            "vegan",
            "tough love",
            "attitude to committing crimes",
            "commander gender",
            "copilot gender",
            "stance on xenos",
            "home system",
            "notranslate",
        ):
            assert binding in lowered, f"format.md misses setting binding {binding!r}"

    def test_documents_all_business_special_semantics(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "(allbusiness)" in text
        assert "all business mode on" in lowered or "all business on" in lowered
        assert "allbusiness-flagged" in lowered or "lines flagged" in lowered
        assert "not selectable" in lowered or "not eligible" in lowered

    def test_documents_filter_plan_quota_and_position_semantics(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        for code in ("filter_count", "filter_unplanned", "filter_position", "filter_unknown"):
            assert code in text
        assert "floor" in lowered
        assert "percent" in lowered and "count" in lowered
        assert "overlap" in lowered or "sum over 100" in lowered
        assert "leading" in lowered
        assert "unfiltered" in lowered
        assert "quota 0" in lowered or "quota of 0" in lowered or "has quota 0" in lowered
        assert "plan" in lowered

    def test_documents_the_allowed_token_formula(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "31" in text
        for token in WIKI_GLOBAL_TOKENS:
            assert token in text, f"format.md misses global token {token}"
        assert "wiki event tokens" in lowered
        assert "master snapshot" in lowered
        assert "master observation" in lowered
        assert "case-insensitive" in lowered
        assert "`$`" in text or "leading `$`" in lowered or "$" in text
        assert "<pirateName>" in text
        assert "<$pirateName>" not in text
        assert "$coreMaterial" in text
        assert "<coreMaterial>" in text
        assert "union" in lowered
        assert "writing rule" in lowered

    def test_documents_delivery_tokens_forbidden_and_user_defined_out_of_scope(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "delivery_token_forbidden" in text
        assert "STYLE" in text
        for token in DELIVERY_TOKENS:
            assert token in text, f"format.md misses delivery token {token}"
        assert "user-defined" in lowered
        assert "@RandomShipName" in text
        assert "out of scope" in lowered

    def test_documents_the_attribution_pair_verbatim_and_no_manifest(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "<!-- Prompted-By:" in text
        assert (
            "<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) "
            "using edcopilot-copilot-events@<version>"
        ) in text
        assert "no manifest" in lowered
        assert "attribution_missing" in text
        assert "attribution_invalid" in text
        assert "tag_conflict" in text
        assert "prompted-by" in lowered

    def test_documents_replace_as_a_global_option(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "REPLACE" in text
        assert "global option" in lowered
        assert "replace_shipped" in text
        assert "replace_unexpected" in text
        assert "replace_missing" in text
        assert "replace_position" in text

    def test_documents_probability_example_and_updatedb_exclusions(self):
        text = _read(FORMAT)
        assert "{N}" in text
        assert "probability_forbidden" in text
        assert "[example]" in text
        assert "[\\example]" in text
        assert "example_wrapper" in text
        assert "UPDATEDB" in text
        assert "updatedb_forbidden" in text

    def test_documents_encoding_line_endings_and_canon_meta_terms(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        for marker in ("ASCII", "0x20", "0x7E", "UTF-8", "BOM", "utf-8-sig"):
            assert marker in text, f"format.md misses {marker!r}"
        assert "attribution comment lines are exempt" in lowered
        for term in CANON_TERMS:
            assert term in text, f"format.md misses canon meta-term {term!r}"
        assert "canon_as_reality" in text
        assert "banned_word" in text

    def test_documents_counts_targets_duplicates_and_master_quirks(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "target_overrides" in text
        assert "target 0" in lowered or "target of 0" in lowered
        assert "capped at 2" in lowered
        for tag in (
            "DefaultCommanderAddress",
            "AdditionalCommanderAddressMale",
            "AdditionalCommanderAddressFemale",
            "AdditionalCommanderAddressNonGender",
            "ConfirmedCommander",
        ):
            assert tag in text, f"format.md misses capped tag {tag!r}"
        assert "uncapped" in lowered
        assert "fnmatchcase" in text
        assert "count_tag" in text
        assert "duplicate" in text
        assert "read-only" in lowered
        assert "never writes it" in lowered
        assert "quirk" in lowered
        assert "blank line closes" in lowered
        assert "img_url=" in text
        assert "unioned" in lowered or "union" in lowered

    def test_documents_the_variation_pointer_and_clean_target_wording(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "variation warning" in lowered
        assert "sameness audit" in lowered
        assert "short name/address/acknowledgement tags" in lowered
        assert "target_total 0 still excludes the tag. a target of 0 excludes" not in lowered
        assert "target of 0" in lowered

    def test_documents_live_mode(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "--live" in text
        assert "tag_conflict" in text
        assert "ignore" in lowered
        assert "does not require" in lowered or "not require" in lowered

    def test_documents_every_validation_code(self):
        text = _read(FORMAT)
        for code in VALIDATION_CODES:
            assert f"`{code}`" in text, f"format.md misses validation code {code!r}"

    def test_documents_validation_levels(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "warnings never fail" in lowered or "warnings do not fail" in lowered
        assert "any error fails" in lowered
        assert "exit 1" in lowered

    def test_links_to_sibling_references(self):
        text = _read(FORMAT)
        for target in (AUDIT, WORKFLOW, WRITING_BRIEF, LORE):
            assert f"]({target})" in text, f"format.md never links to {target}"


class TestWorkflow:
    """Environment variables, profiles, commands, payload, push and git."""

    def test_documents_the_environment_resolution_chains(self):
        text = _read(WORKFLOW)
        lowered = text.lower()
        for name in (*ENV_VARS, "edcopilot-customization-generator.toml", "[roots]", "C:/EDCoPilot"):
            assert name in text, f"workflow.md misses {name!r}"
        assert text.index("EDCPE_CONTENT_ROOT") < text.index(
            "EDCG_CONTENT_DEFINITIONS_ROOT"
        )
        assert "working directory" in lowered or "cwd" in lowered
        assert text.index("EDCPE_EDCOPILOT_ROOT") < text.index(
            "EDCG_EDCOPILOT_ROOT"
        )
        assert text.index("EDCG_EDCOPILOT_ROOT") < text.index("[roots]")
        assert text.index("[roots]") < text.index("C:/EDCoPilot")
        assert "commander" in lowered
        assert "prompted_by" in text
        assert "--profile" in text

    def test_every_environment_variable_the_code_reads_is_documented(self):
        source = (
            SKILL_DIR
            / "scripts"
            / "edcpe"
            / "common"
            / "config.py"
        ).read_text(encoding="utf-8")
        names = set(re.findall(r"EDCPE_[A-Z_]+", source))
        names |= set(re.findall(r"EDCG_[A-Z_]+", source))
        assert names, "config.py reads no EDCPE_*/EDCG_* variables"
        workflow = _read(WORKFLOW)
        missing = sorted(name for name in names if name not in workflow)
        assert not missing, (
            f"workflow.md does not document environment variables: {missing}"
        )
        for name in ENV_VARS:
            assert name in names

    def test_documents_the_content_state_and_live_paths(self):
        text = _read(WORKFLOW)
        for path in (
            "context/copilot-events/profiles/<slug>.json",
            "context/copilot-events/active.txt",
            "generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt",
            "generated/README.md",
            "User custom files/EDCoPilot.SpeechExtensions.Custom.txt",
            "working/EDCoPilot.SpeechExtensions.txt",
            "edcopilot-customization-generator.toml",
            "<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom."
            "<YYYYMMDDTHHMMSS>.txt",
        ):
            assert path in text, f"workflow.md misses path {path!r}"

    def test_documents_profile_slug_rules_and_resolution_precedence(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "^[a-z0-9](?:[a-z0-9-]{0,46}[a-z0-9])?$" in text
        assert "1-48" in text
        assert "lowercase letters, digits and hyphens" in lowered
        assert "--profile" in text and "EDCPE_PROFILE" in text
        assert "active" in lowered
        assert "sole" in lowered
        assert text.index("--profile") < text.index("EDCPE_PROFILE")
        assert "before the command" in lowered or "root-level" in lowered

    def test_documents_the_rules_model_schema_and_key_order(self):
        text = _read(WORKFLOW)
        blocks = re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
        assert blocks, "workflow.md has no JSON schema block"
        schema = blocks[0]
        keys = re.findall(r'^\s{2}"([a-z_]+)":', schema, re.MULTILINE)
        assert keys == [
            "label",
            "personality",
            "tone",
            "themes",
            "filters",
            "target_total",
            "target_overrides",
            "replace_shipped",
            "banned_words",
            "lore_sources",
            "canon_as_reality",
            "language",
        ], f"workflow.md rules schema keys drifted: {keys}"
        lowered = _flat(text).lower()
        assert "twelve keys" in lowered or "12 keys" in lowered
        for key in keys:
            assert key in text

    def test_rules_schema_block_is_the_defaults_document(self):
        import json

        from edcpe.state.rules import SCHEMA_KEYS, default_rules

        text = _read(WORKFLOW)
        blocks = re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
        assert blocks
        data = json.loads(blocks[0])
        assert list(data) == list(SCHEMA_KEYS)
        assert data == default_rules().to_dict()
        assert data["target_total"] == 5
        assert data["replace_shipped"] is False
        assert data["canon_as_reality"] is True
        assert data["language"] == "English"

    def test_documents_balance_rules(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "floor" in lowered
        assert "largest" in lowered and "remainder" in lowered
        assert "same kind" in lowered or "all counts or all percents" in lowered
        assert "mixed" in lowered
        assert "overlap" in lowered or "sum over 100" in lowered
        assert "no balance remainder" in lowered or "no remainder" in lowered

    def test_documents_the_default_target_cap(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "capped at 2" in lowered
        for tag in (
            "DefaultCommanderAddress",
            "AdditionalCommanderAddressMale",
            "AdditionalCommanderAddressFemale",
            "AdditionalCommanderAddressNonGender",
            "ConfirmedCommander",
        ):
            assert tag in text, f"workflow.md misses capped tag {tag!r}"
        assert "default, cap 2" in _flat(text)
        assert "uncapped" in lowered or "not capped" in lowered
        assert "target_total 0" in lowered or "0 still excludes" in lowered
        assert "edcpe: DefaultCommanderAddress: 2 (default, cap 2)" in text

    def test_documents_the_filter_report_model_and_output(self):
        from edcpe.validate.filter_report import SETTING_LABELS

        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert len(SETTING_LABELS) == 30
        for label in SETTING_LABELS:
            assert label in text, f"workflow.md misses filter-report row {label!r}"
        for fragment in (
            "edcpe: filter report: profile",
            "edcpe: lines:",
            "edcpe: filter (",
            "line(s), planned",
            "line(s), unplanned",
            "edcpe: setting",
            "edcpe: warning: setting",
            "edcpe: no silence warnings",
            "- ok",
            "- WARNING",
        ):
            assert fragment in text, f"workflow.md misses filter-report output {fragment!r}"
        assert "isolated" in lowered
        assert "favourable" in lowered
        assert "all business" in lowered
        assert "5%" in text
        assert "notranslate" in text
        assert "silenced" in lowered
        assert "--tag" in text
        assert "warnings never fail" in lowered or "warnings exit 0" in lowered

    def test_documents_every_command_and_exit_code(self):
        text = _read(WORKFLOW)
        for command in COMMANDS:
            assert command in text, f"workflow.md misses command {command!r}"
        assert "4.0.1" in text
        assert "0 success, 1 refused/findings, 2 usage error" in _flat(text)
        assert "`version`" in text

    def test_documents_the_payload_shape(self):
        text = _read(WORKFLOW)
        blocks = re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
        assert len(blocks) >= 2, "workflow.md needs the schema and payload blocks"
        payload = blocks[1]
        for field in ("blocks", "tag", "lines", "provenance", "prompted_by", "model", "thinking_level"):
            assert f'"{field}"' in payload, f"workflow.md payload misses {field!r}"

    def test_documents_write_and_content_output(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "edcpe: wrote <N> tag block(s), <M> phrase(s); file: <path>" in text
        assert "present" in lowered and "family_path" in text
        assert "provenance" in text
        assert "complete content set" in lowered or "complete" in lowered
        assert "atomic" in lowered
        assert "fresh content root" in lowered
        assert '"profile": null' in text or "profile: null" in text

    def test_documents_surgical_merge_and_profile_swap(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "surgical" in lowered
        assert "profile swap" in lowered or "swap" in lowered
        assert "append" in lowered and "replace" in lowered and "remove" in lowered
        assert "tag_conflict" in text
        assert "duplicate" in lowered
        assert "target 0" in lowered
        assert "preserved verbatim" in lowered or "preserve every other line" in lowered
        assert "no-op" in lowered or "no op" in lowered
        assert "feat: deploy copilot events custom file" in lowered

    def test_documents_runtime_commit_and_output_lines(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "edcpe: pushed <N> tag block(s); runtime commit: <short-sha>" in text
        assert (
            "edcpe: pushed <N> tag block(s); auto-commit disabled: commit the "
            "live file in the runtime repository" in text
        )
        assert "edcpe: pushed <N> tag block(s); backup: <path>" in text
        assert (
            "edcpe: pushed <N> tag block(s); no previous live content to back up"
            in text
        )
        assert (
            "edcpe: live copilot blocks already up to date (<N> block(s)); no "
            "backup or commit" in text
        )
        assert "dirty" in lowered
        assert "co-author" in lowered
        assert "auto-commit" in lowered
        assert "restores" in lowered or "restore" in lowered

    def test_documents_backups_runtime_repo_semantics(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "runtime repository" in lowered
        assert ".git" in text
        assert "no parent-directory search" in lowered or "no parent search" in lowered
        assert "backup" in lowered
        assert "UTC" in text
        assert "same-second" in lowered
        assert "0-byte" in lowered or "missing" in lowered
        assert "EDCPE_AUTO_COMMIT" in text
        assert "non-git" in lowered or "not a git repository" in lowered

    def test_documents_top_up_preconditions_and_provenance_ruling(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "became 0" in lowered or "target 0" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered
        assert "provenance" in lowered
        assert "carried over unchanged" in lowered
        assert "top-level" in lowered or "top level" in lowered

    def test_documents_variation_warning_and_trimming_exception(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "warning:" in text
        assert "high repetition risk" in lowered
        assert "more than 8" in lowered or "targets > 8" in lowered or "above 8" in lowered
        assert "fewer than 4" in lowered
        assert "variation source" in lowered
        assert "filter register" in lowered
        assert "exits 0" in lowered or "exit 0" in lowered
        assert "warnings are not errors" in lowered
        assert "applies to existing profiles too" in lowered
        assert "override at 5" in lowered
        assert "sameness gate" in lowered
        assert "human-approved" in lowered or "human approved" in lowered
        assert "trimming exception" in lowered
        assert "capped at 2 for the five short tags" in lowered

    def test_documents_status_and_doctor_lines(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        for line in ("content root", "edcopilot root", "profiles", "rules", "generated", "live"):
            assert line in lowered, f"workflow.md misses status line {line!r}"
        assert "in sync with generated" in lowered
        assert "differs from generated" in lowered
        assert "not configured" in lowered
        assert "always exits 0" in lowered
        for check in (
            "python",
            "custom files folder",
            "runtime repo",
            "speech extensions master",
            "speech extensions live",
        ):
            assert check in lowered, f"workflow.md misses doctor check {check!r}"
        assert "WARN" in text and "FAIL" in text and "OK" in text
        assert "exit" in lowered

    def test_documents_closed_before_push_restart_and_test(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "closed" in lowered
        assert "restart" in lowered
        assert "test" in lowered
        assert "user's action" in lowered or "ask the user" in lowered

    def test_documents_the_git_flow(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "feat: copilot events — <summary>" in text
        assert "fix: copilot events — <summary>" in text
        assert "co-authored-by: 🤖 opencode (<model(s)>) <noreply@opencode.ai>" in lowered
        assert "content repository" in lowered
        assert "runtime deployed-output repository" in lowered or "runtime repository" in lowered
        assert "feat: deploy copilot events custom file" in lowered
        assert "context/copilot-events/" in text
        assert "Copilot-Events-<slug>.txt" in text

    def test_links_to_sibling_references(self):
        text = _read(WORKFLOW)
        for target in (AUDIT, FORMAT, INTERVIEW, WRITING_BRIEF, REVIEW, LORE):
            assert f"]({target})" in text, f"workflow.md never links to {target}"


class TestInterview:
    """The four-phase interview and preview gate."""

    def test_has_exactly_four_phases_in_order(self):
        headings = re.findall(r"(?m)^## PHASE [^\n]+", _read(INTERVIEW))
        assert headings == [
            "## PHASE 1: PROFILE & UPDATE MODE",
            "## PHASE 2: PERSONALITY & CONTENT PLAN",
            "## PHASE 3: TONE, LANGUAGE & LORE RULES",
            "## PHASE 4: PREVIEW",
        ]

    def test_runs_one_phase_at_a_time_prefilled(self):
        lowered = _flat(_read(INTERVIEW)).lower()
        assert "one phase at a time" in lowered
        assert "wait for" in lowered
        assert "profile list" in lowered
        assert "rules show" in lowered
        assert "content" in lowered
        assert "pre-fill" in lowered or "prefilled" in lowered

    def test_documents_persistence_commands(self):
        flat = _flat(_read(INTERVIEW))
        for command in (
            "edcpe.py profile list",
            "edcpe.py profile use",
            "edcpe.py profile new",
            "edcpe.py rules show",
            "edcpe.py rules set",
            "edcpe.py rules list-set",
            "edcpe.py rules target-add",
            "edcpe.py rules target-remove",
            "edcpe.py rules targets",
            "edcpe.py rules theme-add",
            "edcpe.py rules theme-edit",
            "edcpe.py rules theme-remove",
            "edcpe.py rules filter-add",
            "edcpe.py rules filter-edit",
            "edcpe.py rules filter-remove",
        ):
            assert command in flat, f"interview.md misses {command!r}"

    def test_phase_1_asks_profile_update_mode_and_replace(self):
        phase = _phases(_read(INTERVIEW))["PHASE 1: PROFILE & UPDATE MODE"]
        lowered = _flat(phase).lower()
        assert "top-up" in lowered and "full rewrite" in lowered
        assert "never trim" in lowered
        assert "replace_shipped" in phase
        assert "profile new" in lowered
        assert "profile use" in lowered
        assert "profile list" in lowered
        assert "supplement" in lowered

    def test_phase_2_asks_personality_plan_themes_and_filters(self):
        phase = _phases(_read(INTERVIEW))["PHASE 2: PERSONALITY & CONTENT PLAN"]
        lowered = _flat(phase).lower()
        assert "personality" in lowered
        assert "3-7" in phase or "3 to 7" in lowered
        assert "label" in lowered
        assert "theme" in lowered
        assert "filter" in lowered
        assert "rules list-set personality" in lowered
        assert "theme-add" in lowered and "theme-edit" in lowered and "theme-remove" in lowered
        assert "filter-add" in lowered and "filter-edit" in lowered and "filter-remove" in lowered
        assert "target_total" in phase
        assert "recommend" in lowered and "5" in phase
        assert "capped at 2" in lowered or "cap of 2 lines" in lowered
        assert "DefaultCommanderAddress" in phase
        assert "ConfirmedCommander" in phase
        assert "override" in lowered
        assert "target-add" in lowered and "target-remove" in lowered
        assert "global" in lowered
        assert "0 excludes" in lowered or "target 0 excludes" in lowered or "count of 0" in lowered
        assert "shipAIName" in phase
        assert "do not hardcode" in lowered or "not hardcode" in lowered

    def test_phase_2_maps_qualitative_answers_to_filter_quotas(self):
        phase = _flat(_phases(_read(INTERVIEW))["PHASE 2: PERSONALITY & CONTENT PLAN"])
        lowered = phase.lower()
        assert "always" in lowered and "often" in lowered and "sometimes" in lowered
        assert "mostly all business" in lowered
        assert "toughlove" in lowered and "profanity" in lowered
        assert "almost always profanity and innuendo" in lowered
        assert "60-80%" in phase or "60" in phase
        assert "percent" in lowered and "count" in lowered
        assert "quota" in lowered

    def test_phase_2_documents_the_event_star_zero_example(self):
        phase = _flat(_phases(_read(INTERVIEW))["PHASE 2: PERSONALITY & CONTENT PLAN"])
        assert "Event*" in phase
        assert "90" in phase
        assert "user-sample" in phase.lower() or "user sample" in phase.lower()
        assert "rules targets" in phase

    def test_phase_2_relays_variation_warnings_and_builtin_cap(self):
        phase = _flat(_phases(_read(INTERVIEW))["PHASE 2: PERSONALITY & CONTENT PLAN"])
        lowered = phase.lower()
        assert "warning:" in phase
        assert "high-repetition risk" in lowered
        assert "above 8" in lowered
        assert "fewer than 4" in lowered
        assert "variation sources" in lowered
        assert "filter register" in lowered
        assert "variation levers" in lowered
        assert "never force filler" in lowered
        assert "built-in" in lowered
        assert "existing profiles too" in lowered
        assert "override at 5" in lowered
        assert "top-up never trims" in lowered
        assert "profanity" in lowered and "flirt" in lowered
        assert "only if the commander wants" in lowered

    def test_phase_3_asks_tone_language_lore_and_canon(self):
        phase = _flat(_phases(_read(INTERVIEW))["PHASE 3: TONE, LANGUAGE & LORE RULES"])
        lowered = phase.lower()
        assert "tone" in lowered
        assert "language" in lowered
        assert "banned_words" in phase
        assert "lore_sources" in phase
        assert "canon_as_reality" in phase
        assert "never invent" in lowered
        assert "lore-sources.md" in phase
        assert "shipAIName" in phase or "Commander" in phase
        assert "cmdraddress" in phase

    def test_phase_4_is_the_preview_gate_with_filter_samples(self):
        phase = _flat(_phases(_read(INTERVIEW))["PHASE 4: PREVIEW"])
        lowered = phase.lower()
        assert "major tag" in lowered
        assert "major theme" in lowered
        assert "planned filter" in lowered
        assert "quota" in lowered
        assert "approve" in lowered or "approval" in lowered
        assert "12 or fewer" in lowered
        assert "do not proceed" in lowered
        assert "writing-brief.md" in phase
        assert "format.md" in phase

    def test_never_invent_lore_facts(self):
        lowered = _flat(_read(INTERVIEW)).lower()
        assert "never invent lore facts" in lowered
        assert "lore-sources.md" in _read(INTERVIEW)

    def test_links_to_sibling_references(self):
        text = _read(INTERVIEW)
        for target in (FORMAT, WORKFLOW, WRITING_BRIEF, REVIEW, LORE):
            assert f"]({target})" in text, (
                f"interview.md never links to {target}"
            )


class TestWritingBrief:
    """The make-sense checklist, special shapes, token fitness and examples."""

    def test_make_sense_checklist_covers_every_event_group(self):
        text = _flat(_read(WRITING_BRIEF)).lower()
        for group in (
            "general and startup",
            "startup & shutdown",
            "trade & market",
            "route & plotting",
            "supercharging",
            "damage & hull warnings",
            "exploration",
            "system info",
            "body events",
            "friends & social",
            "mining",
            "exo-biology",
            "thargoid",
            "fuel and synthesis",
            "reminder",
            "bounty & crime",
            "on-foot combat",
            "docking & starport",
            "death",
            "combat & pilot scans",
            "powerplay",
        ):
            assert group in text, f"writing-brief.md misses event group {group!r}"
        assert "make sense" in text
        assert "checklist" in text
        assert "@event" in text

    def test_documents_personality_voice(self):
        lowered = _flat(_read(WRITING_BRIEF)).lower()
        assert "personality" in lowered
        assert "voice" in lowered
        assert "shipAIName" in _read(WRITING_BRIEF)
        assert "in character" in lowered

    def test_documents_all_special_shape_tags(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        for tag in (
            "@DefaultCommanderAddress",
            "@AdditionalCommanderAddress",
            "@InsultsFor",
            "@InsultAdjectives",
            "@Crime_stationTamperingMinor",
            "@PowerSalute_",
            "@PowerComment_",
            "@Event",
            "@EventDropAtStation - Coriolis",
        ):
            assert tag in text, f"writing-brief.md misses special-shape tag {tag}"
        assert "not sentences" in lowered or "not a sentence" in lowered
        assert "fragment" in lowered
        assert "gerund" in lowered
        assert "one-liner" in lowered
        assert "names" in lowered and "address" in lowered
        assert "spaces" in lowered or "space" in lowered
        assert "cap of 2 lines" in lowered
        assert "ConfirmedCommander" in text
        assert "override" in lowered

    def test_documents_token_fitness_and_documented_tokens_only(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "token substitution fitness" in lowered
        assert "substitute" in lowered or "read every line aloud" in lowered
        assert "wiki" in lowered
        assert "master-observed" in lowered or "master observed" in lowered
        assert "STYLE" in text
        for token in DELIVERY_TOKENS:
            assert token in text, f"writing-brief.md misses delivery token {token}"
        assert "emote" in lowered
        assert "helper" in lowered
        assert "user-defined" in lowered or "user defined" in lowered

    def test_documents_filter_mix_spread_pacing_and_counts(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "leading" in lowered
        assert "21" in text
        assert "filter plan" in lowered
        assert "quota" in lowered
        assert "mix spread" in lowered or "spread across tags" in lowered
        assert "not all" in lowered or "bunched" in lowered or "spread" in lowered
        assert "theme pacing" in lowered or "pacing" in lowered
        assert "duplicates" in lowered
        assert "ascii" in lowered
        assert "canon as reality" in lowered
        assert "probability" in lowered
        assert "capped at" in lowered
        assert "five short" in lowered
        assert "uncapped" in lowered

    def test_documents_variation_and_sameness(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "## Variation and sameness" in text
        assert "distinct idea" in lowered
        assert "personality statement" in lowered
        assert "themes" in lowered and "tone" in lowered
        assert "filter register" in lowered
        assert "same opener" in lowered
        assert "template" in lowered
        assert "reworded" in lowered
        assert "swapped" in lowered
        assert "never pad" in lowered
        assert "stop and report the tag" in lowered
        assert "distinct-line count" in lowered
        assert "sameness gate" in lowered
        assert "built-in" in lowered
        assert "existing profile" in lowered
        assert "override at 5" in lowered or "target-add ConfirmedCommander 5" in text
        assert "short name/address/acknowledgement tags" in lowered
        section = text.split("## Variation and sameness", 1)[1]
        section_lowered = _flat(section).lower()
        assert "good" in section_lowered and "samey" in section_lowered

    def test_has_explicit_good_and_bad_examples(self):
        text = _read(WRITING_BRIEF)
        assert "## Good example" in text
        assert "## Bad example" in text
        good = text.split("## Good example", 1)[1].split("## Bad example", 1)[0]
        bad = text.split("## Bad example", 1)[1]
        assert "@" in good and "<" in good
        assert "(STYLE:" in bad
        assert "{N}" in bad or "{01000}" in bad
        assert "game" in bad.lower() and "player" in bad.lower()
        lowered = _flat(bad).lower()
        assert "delivery_token_forbidden" in lowered
        assert "filter_unplanned" in lowered
        assert "probability_forbidden" in lowered
        assert "canon_meta" in lowered
        assert "unplanned" in lowered

    def test_links_to_sibling_references(self):
        text = _read(WRITING_BRIEF)
        for target in (FORMAT, REVIEW, LORE, WORKFLOW):
            assert f"]({target})" in text, (
                f"writing-brief.md never links to {target}"
            )


class TestReview:
    """The independent review loop: inputs, checklist, severities, fallback."""

    def test_documents_the_fresh_context_reviewer_and_template(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "assets/reviewer-prompt.md" in text
        assert "fresh context" in lowered
        assert "never the session that wrote" in lowered or "never the authoring session" in lowered
        assert "every tag block" in lowered

    def test_documents_all_inputs_including_filter_report(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "rules file" in lowered
        assert "rules show" in lowered
        assert "rules targets" in lowered
        assert "filter-report" in lowered
        assert "generated family file" in lowered or "copilot-events-" in lowered
        for reference in ("format.md", "writing-brief.md", "lore-sources.md", "audit.md"):
            assert reference in text, f"review.md misses input {reference}"

    def test_checklist_covers_mechanical_and_judgement(self):
        text = _flat(_read(REVIEW)).lower()
        for phrase in (
            "every tag block",
            "plain",
            "no voice tags",
            "personality",
            "event fit",
            "special shape",
            "token fitness",
            "delivery token",
            "leading filter chain",
            "the 21",
            "filter plan",
            "quota",
            "mix spread",
            "near-duplicates",
            "theme balance",
            "canon as reality",
            "tone",
            "banned words",
            "probability",
            "ascii",
            "makes sense",
        ):
            assert phrase in text, f"review.md checklist misses {phrase!r}"

    def test_documents_severities_finding_format_and_rounds(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        for severity in ("Critical", "Important", "Minor"):
            assert severity in text
        assert "Severity" in text and "Tag" in text and "Line" in text
        assert "Issue" in text and "Fix" in text
        assert "Verdict: PASS" in text
        assert "Verdict: CHANGES REQUIRED" in text
        assert "3 review rounds" in lowered
        assert "re-review" in lowered
        assert "unresolved" in lowered
        assert "human" in lowered
        assert "edcpe.py write --payload" in text
        assert "edcpe.py validate" in text

    def test_documents_the_first_round_sameness_audit(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "First-round sameness audit (required)" in text
        assert "round 1" in lowered
        assert "sameness audit" in lowered
        assert "distinct idea" in lowered
        assert "one short phrase" in lowered
        assert "samey" in lowered
        assert "same opening" in lowered
        assert "template" in lowered
        assert "swapped" in lowered
        assert "Sameness audit: all" in text
        assert "Tag | Lines | Distinct ideas | Verdict" in _flat(text)
        assert "filler" in lowered or "padding" in lowered
        assert "interchangeable" in lowered
        assert "reduce @" in text
        assert "rules target-add" in text
        assert "personality" in lowered and "themes" in lowered and "tone" in lowered
        assert "filter quota" in lowered
        assert "never assume" in lowered
        assert "commander decides" in lowered

    def test_documents_the_sameness_gate_fix_loop(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "sameness gate" in lowered
        assert "never pad" in lowered
        assert "lower the affected tags' targets" in lowered
        assert "rules target-add" in text
        assert "remove the excess lines" in lowered
        assert "only human-approved trimming exception" in lowered
        assert "add variation levers" in lowered
        assert "accept as-is" in lowered
        assert "record the choice" in lowered

    def test_documents_fallback_without_subagent(self):
        lowered = _flat(_read(REVIEW)).lower()
        assert "no subagent" in lowered
        assert "unreachable" in lowered
        assert "model fallback chain" in lowered
        assert "fresh session" in lowered
        assert "explicit checklist" in lowered
        assert "never silent self-approval" in lowered

    def test_links_to_sibling_references(self):
        text = _read(REVIEW)
        for target in (AUDIT, FORMAT, WRITING_BRIEF, LORE, WORKFLOW):
            assert f"]({target})" in text, f"review.md never links to {target}"


class TestLoreSources:
    """Where copilot-events lore facts come from and what is out of scope."""

    def test_names_this_profiles_rules_and_lore_sources(self):
        text = _read(LORE)
        lowered = _flat(text).lower()
        assert "lore_sources" in lowered
        assert "themes" in lowered
        assert "context/copilot-events/profiles/<slug>.json" in text
        assert "context/systems/*.md" in text
        assert "context/systems/all.rules.toml" in text
        assert (
            "generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt"
            in text
        )
        assert "existing" in lowered

    def test_names_play_history_and_stable_canon(self):
        lowered = _flat(_read(LORE)).lower()
        assert "play history" in lowered
        assert "stable" in lowered
        assert "elite dangerous canon" in lowered

    def test_forbids_inventing_specific_facts(self):
        lowered = _flat(_read(LORE)).lower()
        assert "never invent" in lowered
        assert "names" in lowered
        assert "dates" in lowered
        assert "events" in lowered
        assert "ask" in lowered

    def test_documents_user_defined_tokens_out_of_scope(self):
        text = _read(LORE)
        lowered = _flat(text).lower()
        assert "user-defined tokens" in lowered
        assert "@RandomShipName" in text
        assert "out of scope" in lowered
        assert "do not" in lowered or "never" in lowered

    def test_links_to_sibling_references(self):
        text = _read(LORE)
        for target in (FORMAT, INTERVIEW, WRITING_BRIEF, REVIEW):
            assert f"]({target})" in text, (
                f"lore-sources.md never links to {target}"
            )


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

    @pytest.mark.parametrize(
        "path",
        [
            SKILL_DIR / "SKILL.md",
            SKILL_DIR / "assets" / "reviewer-prompt.md",
        ],
        ids=lambda path: path.name,
    )
    def test_skill_md_and_assets_relative_links_resolve(self, path: Path):
        text = path.read_text(encoding="utf-8")
        for target in REFERENCE_LINK_RE.findall(text):
            if "://" in target:
                continue
            resolved = (path.parent / target).resolve()
            assert resolved.is_file(), (
                f"{path.name} links to a missing file: {target}"
            )

    def test_skill_md_links_every_reference_and_asset(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        for target in ALL_REFERENCES:
            assert f"](references/{target})" in text, (
                f"SKILL.md never links to references/{target}"
            )
        assert "](assets/rules-example.json)" in text
        assert "](assets/reviewer-prompt.md)" in text
        assert "](assets/generated-readme.md)" in text


class TestCrossDocumentContract:
    """Contract phrases that must hold across SKILL.md and the references."""

    def _all_docs(self) -> str:
        texts = [SKILL_MD.read_text(encoding="utf-8")]
        texts += [
            path.read_text(encoding="utf-8")
            for path in sorted(REFERENCES.glob("*.md"))
        ]
        return "\n".join(texts)

    def test_never_trim_and_the_over_target_stop_rule(self):
        lowered = _flat(self._all_docs()).lower()
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "became 0" in lowered or "target became 0" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered

    def test_commands_are_documented_across_the_skill(self):
        flat = _flat(self._all_docs())
        for command in COMMANDS:
            assert command in flat, f"skill docs never name {command!r}"

    def test_no_identity_strings_anywhere_in_the_docs(self):
        text = self._all_docs()
        cmdr_name_re = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
        names = [
            match.group(0)
            for match in cmdr_name_re.finditer(text)
            if match.group(1) not in {"Example", "Your"}
        ]
        assert names == []
